"""Generic worker queue for parallel task processing."""

import asyncio
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """Status of a task in the queue."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class WorkerTask:
    """A task to be processed by a worker."""

    id: str
    task_type: str
    data: Any
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    retry_count: int = 0


class WorkerQueue:
    """Generic worker queue with configurable workers and task processing."""

    def __init__(
        self,
        num_workers: int,
        worker_fn: Callable,
        max_retries: int = 3,
        name: str = "WorkerQueue",
    ):
        """Initialize worker queue.

        Args:
            num_workers: Number of concurrent workers
            worker_fn: Async function to process tasks (task: WorkerTask) -> Any
            max_retries: Maximum number of retries for failed tasks
            name: Name for logging purposes
        """
        self.num_workers = num_workers
        self.worker_fn = worker_fn
        self.max_retries = max_retries
        self.name = name

        # Queue for pending tasks
        self.task_queue: asyncio.Queue[WorkerTask] = asyncio.Queue()

        # Track task status
        self.tasks: dict[str, WorkerTask] = {}
        self.completed_tasks: list[WorkerTask] = []
        self.failed_tasks: list[WorkerTask] = []

        # Statistics
        self.stats = {
            "total_tasks": 0,
            "completed": 0,
            "failed": 0,
            "in_progress": 0,
        }

        # Worker management
        self.workers: list[asyncio.Task] = []
        self.running = False

    async def add_task(self, task: WorkerTask) -> None:
        """Add a task to the queue.

        Args:
            task: Task to add
        """
        self.tasks[task.id] = task
        self.stats["total_tasks"] += 1
        await self.task_queue.put(task)
        logger.debug(f"[{self.name}] Added task {task.id} ({task.task_type})")

    async def add_tasks(self, tasks: list[WorkerTask]) -> None:
        """Add multiple tasks to the queue.

        Args:
            tasks: List of tasks to add
        """
        for task in tasks:
            await self.add_task(task)

    async def _worker(self, worker_id: int) -> None:
        """Worker coroutine that processes tasks from the queue.

        Args:
            worker_id: ID of this worker
        """
        logger.info(f"[{self.name}] Worker {worker_id} started")

        while self.running:
            try:
                # Get task with timeout to allow checking running flag
                task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)

                # Update status
                task.status = TaskStatus.IN_PROGRESS
                self.stats["in_progress"] += 1

                logger.info(
                    f"[{self.name}] Worker {worker_id} processing task {task.id} ({task.task_type})"
                )

                try:
                    # Process the task
                    result = await self.worker_fn(task)
                    task.result = result
                    task.status = TaskStatus.COMPLETED
                    self.completed_tasks.append(task)
                    self.stats["completed"] += 1
                    self.stats["in_progress"] -= 1

                    logger.info(
                        f"[{self.name}] Worker {worker_id} completed task {task.id}"
                    )

                except Exception as e:
                    logger.error(
                        f"[{self.name}] Worker {worker_id} error on task {task.id}: {e}"
                    )
                    task.error = str(e)
                    task.retry_count += 1

                    # Retry if under max retries
                    if task.retry_count < self.max_retries:
                        logger.info(
                            f"[{self.name}] Retrying task {task.id} (attempt {task.retry_count + 1}/{self.max_retries})"
                        )
                        task.status = TaskStatus.PENDING
                        await self.task_queue.put(task)
                        self.stats["in_progress"] -= 1
                    else:
                        task.status = TaskStatus.FAILED
                        self.failed_tasks.append(task)
                        self.stats["failed"] += 1
                        self.stats["in_progress"] -= 1
                        logger.error(
                            f"[{self.name}] Task {task.id} failed after {self.max_retries} retries"
                        )

                finally:
                    self.task_queue.task_done()

            except asyncio.TimeoutError:
                # No task available, continue to check running flag
                continue

        logger.info(f"[{self.name}] Worker {worker_id} stopped")

    async def start(self) -> None:
        """Start all workers."""
        if self.running:
            logger.warning(f"[{self.name}] Already running")
            return

        self.running = True
        self.workers = [
            asyncio.create_task(self._worker(i)) for i in range(self.num_workers)
        ]
        logger.info(f"[{self.name}] Started {self.num_workers} workers")

    async def stop(self) -> None:
        """Stop all workers gracefully."""
        if not self.running:
            return

        logger.info(f"[{self.name}] Stopping workers...")
        self.running = False

        # Wait for all workers to finish
        await asyncio.gather(*self.workers, return_exceptions=True)
        logger.info(f"[{self.name}] All workers stopped")

    async def wait_until_complete(self) -> None:
        """Wait until all tasks are processed."""
        await self.task_queue.join()
        logger.info(f"[{self.name}] All tasks completed")

    async def run_until_complete(self) -> dict:
        """Start workers, wait for completion, and stop.

        Returns:
            Statistics dictionary
        """
        await self.start()
        await self.wait_until_complete()
        await self.stop()
        return self.get_stats()

    def get_stats(self) -> dict:
        """Get current statistics.

        Returns:
            Dictionary with statistics
        """
        return {
            **self.stats,
            "pending": self.task_queue.qsize(),
            "success_rate": (
                self.stats["completed"] / self.stats["total_tasks"] * 100
                if self.stats["total_tasks"] > 0
                else 0
            ),
        }

    def get_completed_tasks(self) -> list[WorkerTask]:
        """Get list of completed tasks.

        Returns:
            List of completed tasks
        """
        return self.completed_tasks.copy()

    def get_failed_tasks(self) -> list[WorkerTask]:
        """Get list of failed tasks.

        Returns:
            List of failed tasks
        """
        return self.failed_tasks.copy()

#!/bin/bash
set -e

echo "🚀 Executing Architecture Migration"
echo "===================================="
echo ""

# Function to safely move with git
safe_git_mv() {
    local src=$1
    local dst=$2

    if [ -e "$src" ]; then
        # Create destination directory if needed
        mkdir -p "$(dirname "$dst")"

        if [ -d "$src" ]; then
            # For directories, move contents
            echo "📁 Moving $src -> $dst"
            if [ ! -d "$dst" ]; then
                git mv "$src" "$dst" 2>/dev/null || mv "$src" "$dst"
            else
                # Destination exists, merge contents
                for item in "$src"/*; do
                    if [ -e "$item" ]; then
                        local basename=$(basename "$item")
                        git mv "$item" "$dst/$basename" 2>/dev/null || mv "$item" "$dst/$basename"
                    fi
                done
                # Remove empty source directory
                rmdir "$src" 2>/dev/null || true
            fi
        else
            # For files
            echo "📄 Moving $src -> $dst"
            git mv "$src" "$dst" 2>/dev/null || mv "$src" "$dst"
        fi
    else
        echo "⚠️  Skipping $src (does not exist)"
    fi
}

echo "Step 1: Moving infrastructure components..."
safe_git_mv "src/database" "src/infrastructure/database_old"
safe_git_mv "src/scrapers" "src/infrastructure/scrapers_old"
safe_git_mv "src/agents" "src/infrastructure/llm/agents_old"
safe_git_mv "src/workers" "src/infrastructure/workers_old"
safe_git_mv "src/matchers" "src/infrastructure/llm/matchers_old"
safe_git_mv "src/parsers" "src/infrastructure/parsers_old"

echo ""
echo "Step 2: Moving application services..."
mkdir -p src/application/scraping
mkdir -p src/application/matching
mkdir -p src/application/discovery
mkdir -p src/application/company
mkdir -p src/application/job

safe_git_mv "src/services/scraper.py" "src/application/scraping/orchestrator.py"
safe_git_mv "src/services/scraping_job.py" "src/application/scraping/job_service.py"
safe_git_mv "src/services/board_detection.py" "src/application/scraping/board_detection.py"
safe_git_mv "src/services/matching.py" "src/application/matching/service.py"
safe_git_mv "src/services/company_discovery.py" "src/application/discovery/service.py"
safe_git_mv "src/services/company.py" "src/application/company/service.py"
safe_git_mv "src/services/job.py" "src/application/job/service.py"
safe_git_mv "src/services/url_healing.py" "src/application/discovery/url_healing.py"

mkdir -p src/infrastructure/observability
safe_git_mv "src/services/observability.py" "src/infrastructure/observability/service.py"
safe_git_mv "src/services/base.py" "src/core/interfaces/base_service.py"

echo ""
echo "Step 3: Moving presentation layer..."
safe_git_mv "pages" "src/presentation/streamlit/pages_old"
safe_git_mv "src/cli" "src/presentation/cli_old"

echo ""
echo "Step 4: Renaming _old directories to final names..."
# Now rename all _old directories to final names
find src -type d -name "*_old" | while read dir; do
    new_dir="${dir%_old}"
    if [ -d "$new_dir" ] && [ -z "$(ls -A "$new_dir")" ]; then
        rmdir "$new_dir"
    fi
    mv "$dir" "$new_dir"
    echo "✓ Renamed $dir -> $new_dir"
done

echo ""
echo "✅ Migration complete!"
echo ""
echo "Next steps:"
echo "1. Update imports across the codebase"
echo "2. Test that everything still works"
echo "3. Commit the changes"

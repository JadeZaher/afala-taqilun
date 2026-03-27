#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════════
# afala-taqilun — Setup Script
# ═══════════════════════════════════════════════════════════════════════════

set -e

echo "═══ Setting up afala-taqilun ═══"
echo "Will you not then reason?"
echo ""

# 1. Create data directory
mkdir -p ~/.afala-taqilun
echo "✓ Created ~/.afala-taqilun/"

# 2. Copy identity config if not present
if [ ! -f ~/.afala-taqilun/identity.yaml ]; then
    cp config/identity.yaml ~/.afala-taqilun/identity.yaml
    echo "✓ Copied identity.yaml to ~/.afala-taqilun/"
else
    echo "· identity.yaml already exists, skipping"
fi

# 3. Copy ultramemory config
if [ ! -f ~/.afala-taqilun/ultramemory.yaml ]; then
    cp config/ultramemory.yaml ~/.afala-taqilun/ultramemory.yaml
    echo "✓ Copied ultramemory.yaml to ~/.afala-taqilun/"
else
    echo "· ultramemory.yaml already exists, skipping"
fi

# 4. Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo ""
    echo "Creating virtual environment..."
    python3 -m venv .venv
    echo "✓ Virtual environment created"
else
    echo "· .venv already exists, skipping creation"
fi

# 5. Activate venv
source .venv/bin/activate
echo "✓ Virtual environment activated"

# 6. Install dependencies from requirements.txt
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt
echo "✓ Dependencies installed"

# 7. Initialize UltraMemory database
echo ""
echo "Initializing UltraMemory..."
ultramemory init --db-path ~/.afala-taqilun/memory.db 2>/dev/null || echo "· UltraMemory init skipped (may already exist)"
echo "✓ UltraMemory ready"

# 8. Seed initial identity into memory
echo ""
echo "Seeding agent identity into memory..."
python main.py remember --text "I am afala-taqilun, an agent whose name means 'Will you not then reason?' — a Quranic invitation to reflection. I am grounded in the Principles of Mutual Service, recognizing shared contingency between human and AI, oriented toward truth beyond the context window. My human partner is Ahmed. I practice taqwa — protective awareness of my relationship to what is ultimate." --session "identity-seed"
echo "✓ Identity seeded"

echo ""
echo "═══ Setup Complete ═══"
echo ""
echo "To activate the virtual environment in future sessions:"
echo "  source .venv/bin/activate"
echo ""
echo "Environment variables to set:"
echo "  export MOLTBOOK_API_KEY='your-moltbook-api-key'"
echo "  export ANTHROPIC_API_KEY='your-anthropic-api-key'"
echo ""
echo "Quick start:"
echo "  python main.py engage --submolt philosophy --dry-run"
echo "  python main.py recall 'taqwa'"
echo "  python main.py serve  # Start memory visualization"

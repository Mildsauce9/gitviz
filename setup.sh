#!/bin/bash
# Quick setup and test script for GitViz

set -e

echo "================================"
echo "GitViz Setup and Test Script"
echo "================================"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Step 1: Check Python version
echo -e "\n${YELLOW}Step 1: Checking Python version...${NC}"
python3_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $python3_version"

# Step 2: Check if Poetry is installed
echo -e "\n${YELLOW}Step 2: Checking Poetry installation...${NC}"
if command -v poetry &> /dev/null; then
    poetry_version=$(poetry --version)
    echo -e "${GREEN}✓ Poetry installed: $poetry_version${NC}"
else
    echo -e "${RED}✗ Poetry not found. Installing...${NC}"
    curl -sSL https://install.python-poetry.org | python3 -
    export PATH="$HOME/.local/bin:$PATH"
fi

# Step 3: Install dependencies
echo -e "\n${YELLOW}Step 3: Installing dependencies with Poetry...${NC}"
poetry install

# Step 4: Check .env file
echo -e "\n${YELLOW}Step 4: Checking environment configuration...${NC}"
if [ -f ".env" ]; then
    echo -e "${GREEN}✓ .env file exists${NC}"
    if grep -q "GEMINI_API_KEY=" .env; then
        echo -e "${GREEN}✓ GEMINI_API_KEY configured${NC}"
    else
        echo -e "${RED}✗ GEMINI_API_KEY not found in .env${NC}"
        echo "Please add your Gemini API key to .env file"
    fi
else
    echo -e "${RED}✗ .env file not found${NC}"
    echo "Creating .env from .env.example..."
    cp .env.example .env
    echo -e "${YELLOW}Please edit .env and add your API keys${NC}"
    exit 1
fi

# Step 5: Run unit tests
echo -e "\n${YELLOW}Step 5: Running unit tests...${NC}"
if poetry run pytest tests/ -v --tb=short; then
    echo -e "${GREEN}✓ All unit tests passed${NC}"
else
    echo -e "${RED}✗ Some tests failed${NC}"
    exit 1
fi

# Step 6: Test GitHub connection
echo -e "\n${YELLOW}Step 6: Testing GitHub API connection...${NC}"
if poetry run python3 -c "
from tools import GitHubReader
reader = GitHubReader()
repo = reader.connect_to_repo('pallets/flask')
print(f'Successfully connected to {repo.name}')
print(f'Stars: {repo.stargazers_count}')
"; then
    echo -e "${GREEN}✓ GitHub API connection successful${NC}"
else
    echo -e "${RED}✗ GitHub API connection failed${NC}"
    exit 1
fi

# Step 7: Offer test analysis
echo -e "\n${YELLOW}Step 7: Ready for analysis${NC}"
echo "You can now run:"
echo "  poetry run python main.py owner/repo-name"
echo ""
echo "Example:"
echo "  poetry run python main.py pallets/flask --output flask_analysis.json"

echo -e "\n${GREEN}Setup completed successfully!${NC}"
echo -e "See TESTING.md for detailed testing instructions"

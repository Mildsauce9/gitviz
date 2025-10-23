#!/bin/bash

# GitViz Quick Start Script
# This script helps you quickly start both backend and frontend services

set -e  # Exit on error

echo "🚀 GitViz Quick Start"
echo "===================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored messages
print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

# Check if Node.js is installed
check_node() {
    if ! command -v node &> /dev/null; then
        print_error "Node.js is not installed"
        echo "Please install Node.js 16+ from:"
        echo "  - https://nodejs.org/"
        echo "  - Or via Homebrew: brew install node"
        exit 1
    fi
    print_success "Node.js $(node --version) found"
}

# Check if Python is installed
check_python() {
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 is not installed"
        echo "Please install Python 3.9+ from:"
        echo "  - https://www.python.org/"
        echo "  - Or via Homebrew: brew install python"
        exit 1
    fi
    print_success "Python $(python3 --version) found"
}

# Check if MongoDB is running
check_mongodb() {
    if pgrep -x "mongod" > /dev/null; then
        print_success "MongoDB is running"
    else
        print_warning "MongoDB is not running"
        echo "Starting MongoDB..."
        brew services start mongodb-community 2>/dev/null || print_error "Failed to start MongoDB. Please start it manually."
    fi
}

# Install backend dependencies
install_backend() {
    print_info "Installing backend dependencies..."
    pip install -e . > /dev/null 2>&1 || {
        print_error "Failed to install backend dependencies"
        echo "Please run: pip install -e ."
        exit 1
    }
    print_success "Backend dependencies installed"
}

# Install frontend dependencies
install_frontend() {
    if [ ! -d "frontend/node_modules" ]; then
        print_info "Installing frontend dependencies (this may take a few minutes)..."
        cd frontend
        npm install > /dev/null 2>&1 || {
            print_error "Failed to install frontend dependencies"
            echo "Please run: cd frontend && npm install"
            exit 1
        }
        cd ..
        print_success "Frontend dependencies installed"
    else
        print_success "Frontend dependencies already installed"
    fi
}

# Check if port is in use
check_port() {
    local port=$1
    if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null 2>&1 ; then
        print_warning "Port $port is already in use"
        return 1
    fi
    return 0
}

# Kill process on port
kill_port() {
    local port=$1
    print_info "Killing process on port $port..."
    lsof -ti:$port | xargs kill -9 2>/dev/null || true
}

# Main menu
show_menu() {
    echo ""
    echo "What would you like to do?"
    echo "1) Start both backend and frontend"
    echo "2) Start backend only"
    echo "3) Start frontend only"
    echo "4) Install dependencies"
    echo "5) Check system requirements"
    echo "6) Stop all services"
    echo "7) Exit"
    echo ""
    read -p "Enter your choice [1-7]: " choice
}

# Start backend
start_backend() {
    print_info "Starting backend server on port 8000..."
    
    if ! check_port 8000; then
        read -p "Port 8000 is in use. Kill the existing process? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            kill_port 8000
        else
            print_error "Cannot start backend - port 8000 is in use"
            return 1
        fi
    fi
    
    # Start backend in background
    uvicorn api.main:app --reload --host 0.0.0.0 --port 8000 > backend.log 2>&1 &
    BACKEND_PID=$!
    
    # Wait a bit for server to start
    sleep 2
    
    # Check if backend started successfully
    if ps -p $BACKEND_PID > /dev/null; then
        print_success "Backend started (PID: $BACKEND_PID)"
        echo "           API: http://localhost:8000"
        echo "          Docs: http://localhost:8000/docs"
        echo "          Logs: tail -f backend.log"
        return 0
    else
        print_error "Backend failed to start. Check backend.log for errors."
        return 1
    fi
}

# Start frontend
start_frontend() {
    print_info "Starting frontend server on port 3000..."
    
    if ! check_port 3000; then
        read -p "Port 3000 is in use. Kill the existing process? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            kill_port 3000
        else
            print_error "Cannot start frontend - port 3000 is in use"
            return 1
        fi
    fi
    
    cd frontend
    
    # Start frontend in background
    BROWSER=none npm start > ../frontend.log 2>&1 &
    FRONTEND_PID=$!
    
    cd ..
    
    # Wait for frontend to start
    print_info "Waiting for frontend to start..."
    sleep 5
    
    # Check if frontend started successfully
    if ps -p $FRONTEND_PID > /dev/null; then
        print_success "Frontend started (PID: $FRONTEND_PID)"
        echo "           URL: http://localhost:3000"
        echo "          Logs: tail -f frontend.log"
        
        # Open browser
        print_info "Opening browser..."
        sleep 2
        open http://localhost:3000 2>/dev/null || xdg-open http://localhost:3000 2>/dev/null || true
        return 0
    else
        print_error "Frontend failed to start. Check frontend.log for errors."
        return 1
    fi
}

# Stop all services
stop_all() {
    print_info "Stopping all services..."
    kill_port 8000
    kill_port 3000
    print_success "All services stopped"
}

# Main script
main() {
    # Change to script directory
    cd "$(dirname "$0")"
    
    while true; do
        show_menu
        
        case $choice in
            1)
                echo ""
                print_info "Starting all services..."
                check_python
                check_node
                check_mongodb
                
                if start_backend; then
                    if start_frontend; then
                        echo ""
                        print_success "All services started successfully!"
                        echo ""
                        print_info "Access the application at: http://localhost:3000"
                        print_info "API documentation at: http://localhost:8000/docs"
                        echo ""
                        print_warning "Press Ctrl+C to stop all services"
                        
                        # Wait for user interrupt
                        trap "stop_all; exit 0" INT TERM
                        wait
                    else
                        print_error "Frontend failed to start"
                        stop_all
                    fi
                else
                    print_error "Backend failed to start"
                fi
                ;;
            2)
                echo ""
                check_python
                check_mongodb
                start_backend
                echo ""
                print_info "Press Ctrl+C to stop backend"
                trap "kill_port 8000; exit 0" INT TERM
                wait
                ;;
            3)
                echo ""
                check_node
                start_frontend
                echo ""
                print_info "Press Ctrl+C to stop frontend"
                trap "kill_port 3000; exit 0" INT TERM
                wait
                ;;
            4)
                echo ""
                print_info "Installing all dependencies..."
                check_python
                check_node
                install_backend
                install_frontend
                print_success "All dependencies installed"
                ;;
            5)
                echo ""
                print_info "Checking system requirements..."
                check_python
                check_node
                check_mongodb
                
                if [ -f "pyproject.toml" ]; then
                    print_success "Backend project files found"
                fi
                
                if [ -f "frontend/package.json" ]; then
                    print_success "Frontend project files found"
                fi
                
                if [ -d "frontend/node_modules" ]; then
                    print_success "Frontend dependencies installed"
                else
                    print_warning "Frontend dependencies not installed"
                fi
                
                print_success "System requirements check complete"
                ;;
            6)
                echo ""
                stop_all
                ;;
            7)
                echo ""
                print_info "Goodbye! 👋"
                exit 0
                ;;
            *)
                print_error "Invalid choice. Please select 1-7."
                ;;
        esac
        
        echo ""
        read -p "Press Enter to continue..."
    done
}

# Run main script
main

#!/bin/bash

echo "================================================"
echo "  AgriInsure Platform Setup"
echo "  Team Hustle Hub"
echo "================================================"

# Create project directory structure
echo "Creating project structure..."
mkdir -p models
mkdir -p data
mkdir -p logs
mkdir -p static
mkdir -p reports

# Create virtual environment
echo "Creating Python virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install requirements
echo "Installing Python dependencies..."
pip install -r requirements.txt

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating .env file..."
    cat > .env << EOL
# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=True

# API Keys (Add your actual keys)
SENTINEL_HUB_CLIENT_ID=your_client_id
SENTINEL_HUB_CLIENT_SECRET=your_client_secret
OPENWEATHER_API_KEY=your_api_key

# Database Configuration
DATABASE_URL=postgresql://user:password@localhost:5432/agrinsure

# AWS Configuration (Optional)
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_S3_BUCKET=agrinsure-data

# Model Configuration
MODEL_DIR=models
DATA_DIR=data
EOL
    echo ".env file created. Please update with your actual API keys."
fi

# Train initial models
echo "Training ML models (this may take a few minutes)..."
python train_models.py

# Create database tables (if using PostgreSQL)
echo "Setting up database..."
# python setup_database.py

echo ""
echo "================================================"
echo "  Setup Complete!"
echo "================================================"
echo ""
echo "To start the backend server:"
echo "  source venv/bin/activate"
echo "  python app.py"
echo ""
echo "Or using uvicorn:"
echo "  uvicorn app:app --reload --host 0.0.0.0 --port 8000"
echo ""
echo "To run data collection:"
echo "  python data_collection.py"
echo ""
echo "To train models:"
echo "  python train_models.py"
echo ""
echo "API will be available at: http://localhost:8000"
echo "API docs available at: http://localhost:8000/docs"
echo ""
echo "================================================"
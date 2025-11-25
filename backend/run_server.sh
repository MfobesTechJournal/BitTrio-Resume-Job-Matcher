#!/bin/bash
# Script to run the FastAPI backend server with Uvicorn

# Activate virtual environment if needed
# source venv/bin/activate

uvicorn main:app --host 0.0.0.0 --port 8000 --reload

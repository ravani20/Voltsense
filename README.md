# VoltSense

VoltSense is a battery intelligence and monitoring platform designed to support battery health assessment, performance analytics, and predictive insights.

## Key Features

- Battery, vehicle, and measurement management.
- Battery health and State of Health (SOH) assessment.
- Battery degradation and Remaining Useful Life (RUL) prediction.
- Multimodal battery intelligence using electrochemical impedance and pulse-related features.
- Operating anomaly detection.
- Analytics dashboard and battery inspection workflows.
- Authenticated API access.

## Technology Stack

**Backend:** Python, FastAPI, SQLAlchemy, Pydantic, PostgreSQL, scikit-learn.

**Frontend:** React, TypeScript, Vite.

**Machine Learning:** Random Forest models and Isolation Forest anomaly detection.

## Project Structure

- `backend/app/` — API, database, services, and ML implementation.
- `backend/artifacts/` — trained model artifacts, metadata, and evaluation reports.
- `backend/datasets/` — dataset documentation, manifests, and processed-data descriptions.
- `backend/migrations/` — database migrations.
- `backend/tests/` — ML and backend tests.
- `frontend/` — React application.

## Running Locally

### Backend

1. Create and activate a Python virtual environment.
2. Install the backend dependencies.
3. Configure the required environment variables in a local `.env` file.
4. Configure the PostgreSQL database.
5. Run database migrations.
6. Start the FastAPI server using Uvicorn.

### Frontend

1. Navigate to `frontend/`.
2. Install dependencies using `npm install`.
3. Start the development server using `npm run dev`.

## Machine Learning Notes

The included KIT NMC models are research candidates. Their predictions are intended for demonstration and research purposes, not production battery safety decisions.

The operating anomaly model is an exploratory outlier detector and is not a thermal-runaway detection or battery-protection system.

Model evaluation and dataset documentation are included in the repository.

## Security

Do not commit `.env` files, credentials, access tokens, or other secrets. Configure environment variables locally.

## Project Status

VoltSense is a working prototype with tested backend authentication, API functionality, and machine-learning inference endpoints.

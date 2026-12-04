"""Run Churn Copilot on the local machine."""
import uvicorn


if __name__ == "__main__":
    uvicorn.run("churn_copilot.main:app", host="127.0.0.1", port=8000)

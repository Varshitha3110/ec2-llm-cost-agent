from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
from services import (
    APP_SERVERS,
    fetch_prometheus_metrics,
    fetch_ec2_metadata,
    run_llm_cost_analysis
)

app = FastAPI(
    title="EC2 AI Optimization & Cost Agent",
    version="1.0.0"
)

# Enable CORS for React Frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalysisRequest(BaseModel):
    days: int = Field(default=1, ge=1, le=30, description="Evaluation window in days (1-30)")


@app.get("/")
def read_root():
    return {"status": "ok", "message": "EC2 Cost Agent Backend Running"}


@app.get("/api/metrics")
def get_live_metrics(days: int = Query(default=1, ge=1, le=30)):
    """
    FREE / FAST ENDPOINT
    Fetches raw Prometheus telemetry for N days & EC2 metadata only.
    Does NOT invoke AWS Bedrock.
    """
    try:
        metrics = fetch_prometheus_metrics(days=days)
        ec2_metadata = fetch_ec2_metadata(APP_SERVERS)
        return {
            "status": "success",
            "days": days,
            "raw_metrics": metrics,
            "ec2_metadata": ec2_metadata
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch metrics: {str(e)}")


@app.post("/api/analyze")
def analyze_infrastructure(req: AnalysisRequest):
    """
    PAID / ON-DEMAND ENDPOINT
    Invokes AWS Bedrock Nova Engine for AI-driven rightsizing analysis over N days.
    Triggered only when the user explicitly clicks 'Run AI Analysis'.
    """
    try:
        metrics = fetch_prometheus_metrics(days=req.days)
        ec2_metadata = fetch_ec2_metadata(APP_SERVERS)
        
        # Invokes Bedrock LLM with N-days metrics
        analysis_markdown = run_llm_cost_analysis(metrics, ec2_metadata)
        
        return {
            "status": "success",
            "days": req.days,
            "raw_metrics": metrics,
            "ec2_metadata": ec2_metadata,
            "llm_recommendation": analysis_markdown
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Analysis Failed: {str(e)}")
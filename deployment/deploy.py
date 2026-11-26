#!/usr/bin/env python3
"""
Deploy IT ServiceDesk Agent to Vertex AI Agent Engine.

Usage:
    python deployment/deploy.py --project my-project --region us-central1
    python deployment/deploy.py --project my-project --region us-central1 --update
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import vertexai
from vertexai import agent_engines

from config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def build_agent_spec() -> dict:
    """Build the agent specification for Vertex AI Agent Engine."""
    settings = get_settings()

    # Requirements for the agent
    requirements = [
        "google-cloud-aiplatform>=1.50.0",
        "google-adk>=0.2.0",
        "vertexai>=1.50.0",
        "google-generativeai>=0.7.0",
        "langchain-google-vertexai>=1.0.0",
        "langchain-core>=0.2.0",
        "chromadb>=0.5.0",
        "sentence-transformers>=3.0.0",
        "httpx>=0.27.0",
        "pydantic>=2.7.0",
        "pydantic-settings>=2.3.0",
        "python-dotenv>=1.0.0",
        "tenacity>=8.3.0",
        "structlog>=24.1.0",
        "pypdf>=4.0.0",
        "python-docx>=1.1.0",
        "beautifulsoup4>=4.12.0",
    ]

    # Extra packages to include
    extra_packages = ["./agent", "./tools", "./knowledge", "./config"]

    return {
        "display_name": "IT ServiceDesk Agent",
        "description": "企業內部 IT 服務台智能助手 - 支援工單管理、知識庫查詢、多輪對話",
        "requirements": requirements,
        "extra_packages": extra_packages,
        "env_vars": {
            "GOOGLE_CLOUD_PROJECT": settings.vertex_ai.project_id,
            "GOOGLE_CLOUD_LOCATION": settings.vertex_ai.location,
            "TICKETING_API_BASE_URL": settings.ticketing.api_base_url,
            "TICKETING_API_KEY": settings.ticketing.api_key,
            "CHROMA_DB_PATH": "/tmp/chromadb",
            "SESSION_TTL_HOURS": str(settings.session.ttl_hours),
            "LOG_LEVEL": settings.logging.level,
        },
    }


def deploy_agent(
    project_id: str,
    location: str,
    staging_bucket: str | None = None,
    service_account: str | None = None,
    update_agent_id: str | None = None,
) -> str:
    """Deploy or update agent to Vertex AI Agent Engine."""

    logger.info("Initializing Vertex AI", extra={"project": project_id, "location": location})
    vertexai.init(project=project_id, location=location, staging_bucket=staging_bucket)

    agent_spec = build_agent_spec()

    if update_agent_id:
        logger.info("Updating existing agent", extra={"agent_id": update_agent_id})
        agent_engine = agent_engines.get(update_agent_id)
        agent_engine.update(**agent_spec)
        logger.info("Agent updated successfully", extra={"resource_name": agent_engine.resource_name})
        return agent_engine.resource_name
    else:
        logger.info("Creating new agent")
        agent_engine = agent_engines.create(agent_spec=agent_spec, service_account=service_account)
        logger.info("Agent created successfully", extra={"resource_name": agent_engine.resource_name})
        return agent_engine.resource_name


def test_agent(agent_resource_name: str, test_query: str = "你好，請問如何建立工單？") -> dict:
    """Test the deployed agent with a sample query."""
    logger.info("Testing agent", extra={"agent": agent_resource_name})

    agent_engine = agent_engines.get(agent_resource_name)

    # Create a session
    session = agent_engine.create_session(user_id="test-user")
    session_id = session["id"]

    # Send query
    response = agent_engine.stream_query(
        user_id="test-user", session_id=session_id, message=test_query
    )

    # Collect response
    full_response = ""
    for chunk in response:
        if "content" in chunk:
            full_response += chunk["content"]

    logger.info("Test completed", extra={"response_length": len(full_response)})
    return {"session_id": session_id, "response": full_response}


def main():
    parser = argparse.ArgumentParser(description="Deploy IT ServiceDesk Agent to Vertex AI")
    parser.add_argument("--project", required=True, help="GCP Project ID")
    parser.add_argument("--region", default="us-central1", help="Vertex AI region")
    parser.add_argument("--staging-bucket", help="GCS staging bucket (gs://...)")
    parser.add_argument("--service-account", help="Service account for Agent Engine")
    parser.add_argument("--update", help="Update existing agent (provide agent ID)")
    parser.add_argument("--test", action="store_true", help="Test agent after deployment")
    parser.add_argument("--test-query", default="你好，請問如何建立工單？", help="Test query")

    args = parser.parse_args()

    # Validate environment
    if not args.staging_bucket:
        logger.warning("No staging bucket provided, using default")

    try:
        resource_name = deploy_agent(
            project_id=args.project,
            location=args.region,
            staging_bucket=args.staging_bucket,
            service_account=args.service_account,
            update_agent_id=args.update,
        )

        print("\n✅ Deployment successful!")
        print(f"Agent Resource: {resource_name}")
        print(f"Agent ID: {resource_name.split('/')[-1]}")

        if args.test:
            print(f"\n🧪 Testing agent with: '{args.test_query}'")
            result = test_agent(resource_name, args.test_query)
            print(f"Session: {result['session_id']}")
            print(f"Response: {result['response'][:500]}...")

    except Exception as e:
        logger.exception("Deployment failed")
        print(f"\n❌ Deployment failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

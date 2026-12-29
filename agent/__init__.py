"""Text-only repair visit simulation."""
import os

# Tests import the graph directly. Keep them offline too, even on a laptop
# configured for another project. Only the explicit trace context opts in.
for flag in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING", "LANGCHAIN_TRACING_V2"):
    os.environ[flag] = "false"

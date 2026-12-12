from pathlib import Path
from setuptools import setup, find_packages

setup(
    name="loan-user-agentic-python-service",
    version="0.1.0",
    packages=find_packages(),
    package_data={"src": ["prompts/v*/*.txt", "skills/*/SKILL.md"]},
    install_requires=Path(__file__).with_name("requirements.txt").read_text().splitlines(),
    python_requires=">=3.11,<4",
)

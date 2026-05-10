"""
Provider layer — plug-and-play cloud provider abstraction.

This package contains the Adapter + Factory pattern that makes the
cloud backend swappable. To add a new provider (e.g., AWS, GCP):

1. Create a new file (e.g., aws_provider.py)
2. Implement the CloudProvider ABC from base.py
3. Register it in factory.py

Zero changes needed in the API or service layers.
"""

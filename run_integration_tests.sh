#!/bin/bash
# Run integration tests that launch actual EC2 instances
# WARNING: This will incur AWS costs!

set -e

echo "=========================================="
echo "EC2 Bootstrap Integration Tests"
echo "=========================================="
echo ""
echo "⚠️  WARNING: This will launch a g6.12xlarge instance!"
echo "⚠️  This will incur AWS costs!"
echo ""
echo "Prerequisites:"
echo "  - AWS credentials configured"
echo "  - instance.json properly configured"
echo "  - SSH key available"
echo ""
read -p "Continue? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "Aborted."
    exit 1
fi

echo ""
echo "🚀 Running integration tests..."
echo ""

# Run only integration tests with verbose output
pytest tests/integration/ -v -s -m integration

echo ""
echo "✅ Integration tests complete!"

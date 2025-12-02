#!/usr/bin/env python3
"""
Command-line interface for EC2 Bootstrap.
"""

import argparse
import sys
from pathlib import Path

from ec2_bootstrap.ec2 import launch_instance
from ec2_bootstrap.initialize import init_existing_instance
from ec2_bootstrap.config import validate_config_file, print_validation_errors


def validate_configs(args):
    """Validate configuration files."""
    config_types = {
        'instance': args.instance_config,
        'containers': args.containers_config,
        'models': args.models_config,
        'repos': args.repos_config,
        's3': args.s3_config,
    }
    
    all_valid = True
    for config_type, config_path in config_types.items():
        if not Path(config_path).exists():
            print(f'⚠️  {config_type}.json not found, skipping')
            continue
        
        print(f'Validating {config_path}...')
        is_valid, errors = validate_config_file(config_path, config_type, strict=True)
        
        if is_valid:
            print(f'✅ {config_type}.json is valid')
        else:
            print_validation_errors(errors, config_type)
            all_valid = False
    
    if all_valid:
        print('\n✅ All configuration files are valid!')
        sys.exit(0)
    else:
        print('\n❌ Some configuration files have errors')
        sys.exit(1)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="ec2-bootstrap",
        description="Bootstrap EC2 instances with containers, models, and repositories",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Launch new instance with full bootstrap
  ec2-bootstrap --instance-type g4dn.xlarge --init all

  # Launch without initialization
  ec2-bootstrap --instance-type g6e.48xlarge

  # Bootstrap existing instance
  ec2-bootstrap --hostname g6e-48xlarge --init all

  # Bootstrap with specific components
  ec2-bootstrap --hostname my-instance --init containers
  ec2-bootstrap --hostname my-instance --init repos
  ec2-bootstrap --hostname my-instance --init models

  # Validate configuration files
  ec2-bootstrap validate-config

For more information, visit: https://github.com/yourusername/ec2-bootstrap
        """,
    )
    
    # Subcommands
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Validate command
    validate_parser = subparsers.add_parser(
        'validate-config',
        help='Validate configuration files against schemas'
    )
    validate_parser.add_argument(
        "--instance-config",
        default="instance.json",
        help="Path to instance config file (default: instance.json)",
    )
    validate_parser.add_argument(
        "--containers-config",
        default="containers.json",
        help="Path to containers config file (default: containers.json)",
    )
    validate_parser.add_argument(
        "--models-config",
        default="models.json",
        help="Path to models config file (default: models.json)",
    )
    validate_parser.add_argument(
        "--repos-config",
        default="repos.json",
        help="Path to repos config file (default: repos.json)",
    )
    validate_parser.add_argument(
        "--s3-config",
        default="s3.json",
        help="Path to S3 config file (default: s3.json)",
    )

    # Instance specification (not required if using subcommand)
    instance_group = parser.add_mutually_exclusive_group(required=False)
    instance_group.add_argument(
        "--instance-type",
        help="EC2 instance type for new instance (e.g., g4dn.xlarge, p3.2xlarge)",
    )
    instance_group.add_argument(
        "--hostname", help="SSH hostname of existing instance to initialize (e.g., g6e-48xlarge)"
    )

    # Bootstrap options
    parser.add_argument(
        "--init",
        choices=["containers", "repos", "models", "all"],
        help="Bootstrap instance (containers: Docker images, repos: GitHub repos, models: HuggingFace models, all: everything)",
    )

    # Configuration files
    parser.add_argument(
        "--instance-config",
        default="instance.json",
        help="Path to instance config file (default: instance.json)",
    )
    parser.add_argument(
        "--containers-config",
        default="containers.json",
        help="Path to containers config file (default: containers.json)",
    )
    parser.add_argument(
        "--models-config",
        default="models.json",
        help="Path to models config file (default: models.json)",
    )
    parser.add_argument(
        "--repos-config",
        default="repos.json",
        help="Path to repos config file (default: repos.json)",
    )
    parser.add_argument(
        "--s3-config",
        default="s3.json",
        help="Path to S3 config file (default: s3.json)",
    )

    # Version
    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")

    args = parser.parse_args()
    
    # Handle validate-config command
    if args.command == 'validate-config':
        validate_configs(args)
        return

    # Validate config files exist
    config_files = {
        "instance": args.instance_config,
        "containers": args.containers_config,
        "models": args.models_config,
        "repos": args.repos_config,
        "s3": args.s3_config,
    }

    # Check instance config always exists
    if not Path(config_files["instance"]).exists():
        print(f"Error: Instance config file not found: {config_files['instance']}")
        print("Create instance.json with your EC2 configuration.")
        sys.exit(1)

    # Check other configs only if init is specified
    if args.init:
        if args.init in ["containers", "all"] and not Path(config_files["containers"]).exists():
            print(f"Warning: Containers config not found: {config_files['containers']}")

        if args.init in ["models", "all"] and not Path(config_files["models"]).exists():
            print(f"Warning: Models config not found: {config_files['models']}")

        if args.init in ["repos", "all"] and not Path(config_files["repos"]).exists():
            print(f"Warning: Repos config not found: {config_files['repos']}")

    try:
        # Initialize existing instance mode
        if args.hostname:
            if not args.init:
                print("Error: --init is required when using --hostname")
                sys.exit(1)

            init_existing_instance(
                args.hostname,
                args.init,
                args.instance_config,
                args.repos_config,
                args.models_config,
                args.containers_config,
                args.s3_config,
            )

        # Launch new instance mode
        else:
            launch_instance(
                args.instance_type,
                args.init,
                args.instance_config,
                args.repos_config,
                args.models_config,
                args.containers_config,
                args.s3_config,
            )

    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        sys.exit(130)
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

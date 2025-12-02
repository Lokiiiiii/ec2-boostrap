#!/usr/bin/env python3
"""
Script to launch an EC2 instance with specified configuration.
Usage: python launch_ec2.py --instance-type <type>

Note: This is a legacy script. Use the 'ec2-bootstrap' command instead.
"""

import argparse
import sys

from ec2_bootstrap import launch_instance, init_existing_instance


def main():
    parser = argparse.ArgumentParser(
        description='Launch an EC2 instance with Deep Learning AMI or initialize existing instance'
    )
    parser.add_argument(
        '--instance-type',
        help='EC2 instance type (e.g., g4dn.xlarge, p3.2xlarge)'
    )
    parser.add_argument(
        '--init',
        choices=['containers', 'repos', 'models', 'all'],
        help='Initialize instance (containers: download containers, repos: clone GitHub repos, models: download HF models, all: everything)'
    )
    parser.add_argument(
        '--repos-config',
        default='repos.json',
        help='Path to repos config file (default: repos.json)'
    )
    parser.add_argument(
        '--models-config',
        default='models.json',
        help='Path to models config file (default: models.json)'
    )
    parser.add_argument(
        '--containers-config',
        default='containers.json',
        help='Path to containers config file (default: containers.json)'
    )
    parser.add_argument(
        '--instance-config',
        default='instance.json',
        help='Path to instance config file (default: instance.json)'
    )
    parser.add_argument(
        '--hostname',
        help='SSH hostname of existing instance to initialize (e.g., g6e-48xlarge)'
    )
    
    args = parser.parse_args()
    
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
            args.containers_config
        )
    # Launch new instance mode
    else:
        if not args.instance_type:
            print("Error: --instance-type is required when launching a new instance")
            sys.exit(1)
        launch_instance(
            args.instance_type, 
            args.init, 
            args.instance_config,
            args.repos_config, 
            args.models_config, 
            args.containers_config
        )


if __name__ == '__main__':
    main()

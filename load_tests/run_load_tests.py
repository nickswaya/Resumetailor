#!/usr/bin/env python3
"""
Load testing runner for the Resume Builder API.
Provides different test scenarios and automated reporting.
"""

import os
import sys
import argparse
import subprocess
import time
import json
from datetime import datetime
from pathlib import Path

def run_load_test(host: str, test_scenario: str, duration: str = "5m", users: int = 10, spawn_rate: int = 2):
    """Run a specific load test scenario"""
    
    # Ensure logs directory exists
    logs_dir = Path("load_test_results")
    logs_dir.mkdir(exist_ok=True)
    
    # Generate timestamp for unique filenames
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Configure output files
    html_report = logs_dir / f"{test_scenario}_{timestamp}.html"
    csv_stats = logs_dir / f"{test_scenario}_{timestamp}_stats.csv"
    csv_failures = logs_dir / f"{test_scenario}_{timestamp}_failures.csv"
    
    # Build locust command
    cmd = [
        "locust",
        "-f", "locustfile.py",
        "--host", host,
        "--users", str(users),
        "--spawn-rate", str(spawn_rate),
        "--run-time", duration,
        "--headless",
        "--html", str(html_report),
        "--csv", str(csv_stats.with_suffix("")),  # Locust adds the suffix
    ]
    
    # Add scenario-specific configurations
    if test_scenario == "smoke":
        cmd.extend(["--users", "5", "--spawn-rate", "1"])
    elif test_scenario == "load":
        cmd.extend(["--users", "20", "--spawn-rate", "4"])
    elif test_scenario == "stress":
        cmd.extend(["--users", "50", "--spawn-rate", "10"])
    elif test_scenario == "spike":
        cmd.extend(["--users", "100", "--spawn-rate", "25"])
    
    print(f"Starting {test_scenario} test against {host}")
    print(f"Users: {users}, Spawn Rate: {spawn_rate}, Duration: {duration}")
    print(f"Command: {' '.join(cmd)}")
    print("-" * 60)
    
    try:
        # Run the test
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        
        print("Load test completed successfully!")
        print(f"HTML report: {html_report}")
        print(f"CSV stats: {csv_stats}")
        
        # Parse and display summary
        if html_report.exists():
            print(f"\nOpen the HTML report to view detailed results:")
            print(f"file://{html_report.absolute()}")
        
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"Load test failed with exit code {e.returncode}")
        print(f"Error output: {e.stderr}")
        return False
    except KeyboardInterrupt:
        print("\nLoad test interrupted by user")
        return False


def run_health_check(host: str) -> bool:
    """Run a quick health check before load testing"""
    import requests
    
    try:
        print(f"Checking system health at {host}...")
        response = requests.get(f"{host}/health/live", timeout=10)
        
        if response.status_code == 200:
            print("✅ System is alive and ready for testing")
            return True
        else:
            print(f"❌ System health check failed: {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed to connect to {host}: {e}")
        return False


def generate_test_summary():
    """Generate a summary of all test results"""
    results_dir = Path("load_test_results")
    
    if not results_dir.exists():
        print("No test results found")
        return
    
    html_files = list(results_dir.glob("*.html"))
    csv_files = list(results_dir.glob("*_stats.csv"))
    
    print(f"\nFound {len(html_files)} test result files")
    print("\nRecent test results:")
    
    for html_file in sorted(html_files, reverse=True)[:5]:
        print(f"  - {html_file.name}")
        print(f"    file://{html_file.absolute()}")
    
    # Parse CSV files for quick summary
    print("\nQuick Statistics Summary:")
    for csv_file in sorted(csv_files, reverse=True)[:3]:
        try:
            import pandas as pd
            df = pd.read_csv(csv_file)
            
            if not df.empty:
                total_requests = df['Request Count'].sum()
                avg_response_time = df['Average Response Time'].mean()
                max_response_time = df['Max Response Time'].max()
                failure_count = df['Failure Count'].sum()
                
                print(f"\n  {csv_file.name}:")
                print(f"    Total Requests: {total_requests}")
                print(f"    Avg Response Time: {avg_response_time:.2f}ms")
                print(f"    Max Response Time: {max_response_time:.2f}ms")
                print(f"    Failures: {failure_count}")
                
        except ImportError:
            print("    (Install pandas to see detailed CSV statistics)")
        except Exception as e:
            print(f"    Error reading {csv_file.name}: {e}")


def main():
    """Main load testing runner"""
    parser = argparse.ArgumentParser(description="Resume Builder Load Testing Suite")
    
    parser.add_argument("--host", 
                       default="http://localhost:8000",
                       help="Target host URL (default: http://localhost:8000)")
    
    parser.add_argument("--scenario",
                       choices=["smoke", "load", "stress", "spike", "custom"],
                       default="smoke",
                       help="Test scenario to run")
    
    parser.add_argument("--users",
                       type=int,
                       default=10,
                       help="Number of concurrent users (for custom scenario)")
    
    parser.add_argument("--spawn-rate",
                       type=int,
                       default=2,
                       help="Rate of spawning users per second")
    
    parser.add_argument("--duration",
                       default="5m",
                       help="Test duration (e.g., 5m, 10s, 1h)")
    
    parser.add_argument("--skip-health-check",
                       action="store_true",
                       help="Skip pre-test health check")
    
    parser.add_argument("--summary",
                       action="store_true",
                       help="Show summary of previous test results")
    
    args = parser.parse_args()
    
    if args.summary:
        generate_test_summary()
        return
    
    # Pre-flight health check
    if not args.skip_health_check:
        if not run_health_check(args.host):
            print("System health check failed. Aborting load test.")
            print("Use --skip-health-check to bypass this check.")
            sys.exit(1)
        time.sleep(2)  # Brief pause after health check
    
    # Run the selected test scenario
    success = run_load_test(
        host=args.host,
        test_scenario=args.scenario,
        duration=args.duration,
        users=args.users,
        spawn_rate=args.spawn_rate
    )
    
    if not success:
        sys.exit(1)
    
    print("\n" + "="*60)
    print("Load test completed! 🎉")
    print("\nNext steps:")
    print("1. Review the HTML report for detailed analysis")
    print("2. Check application logs for errors or performance issues")
    print("3. Monitor system resources during peak load")
    print("4. Run --summary to compare with previous tests")
    

if __name__ == "__main__":
    main()
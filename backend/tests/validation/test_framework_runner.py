"""
Comprehensive Test Framework Runner

Main orchestrator for running all validation tests with:
- Comprehensive reporting and metrics
- Performance benchmarks
- Data quality scorecards
- CI/CD integration support
- Test result aggregation and analysis
"""

import pytest
import sys
import os
import json
import time
import statistics
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import subprocess
import argparse

# Add current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


class ValidationTestRunner:
    """Main test runner for comprehensive validation framework."""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._load_default_config()
        self.results = {}
        self.start_time = None
        self.end_time = None
        
    def _load_default_config(self) -> Dict[str, Any]:
        """Load default configuration for test runner."""
        return {
            "test_suites": {
                "database_integrity": {
                    "module": "test_database_integrity",
                    "critical": True,
                    "timeout": 1800,  # 30 minutes
                    "markers": ["database", "integration", "rls"]
                },
                "api_validation": {
                    "module": "test_api_validation", 
                    "critical": True,
                    "timeout": 2400,  # 40 minutes
                    "markers": ["api", "integration", "auth", "performance"]
                },
                "sdv_pipeline": {
                    "module": "test_sdv_pipeline",
                    "critical": False,
                    "timeout": 3600,  # 1 hour
                    "markers": ["sdv", "integration"]
                },
                "ui_integration": {
                    "module": "test_ui_integration",
                    "critical": False,
                    "timeout": 2400,  # 40 minutes
                    "markers": ["browser", "ui", "integration"]
                },
                "load_testing": {
                    "module": "test_load_testing",
                    "critical": False,
                    "timeout": 3600,  # 1 hour
                    "markers": ["performance", "load", "slow"]
                }
            },
            "reporting": {
                "html_report": True,
                "json_report": True,
                "junit_xml": True,
                "coverage_report": True,
                "benchmark_report": True
            },
            "thresholds": {
                "min_test_coverage": 80,
                "max_test_duration": 7200,  # 2 hours
                "min_success_rate": 85,
                "max_avg_response_time": 2.0
            },
            "ci_integration": {
                "fail_on_critical_failure": True,
                "generate_artifacts": True,
                "upload_results": False
            }
        }
    
    def run_all_suites(self, suites: Optional[List[str]] = None) -> Dict[str, Any]:
        """Run all or specified test suites."""
        self.start_time = datetime.now()
        print(f"🚀 Starting Comprehensive Validation Test Run at {self.start_time}")
        print("=" * 80)
        
        # Determine which suites to run
        if suites is None:
            suites = list(self.config["test_suites"].keys())
        
        # Run each test suite
        for suite_name in suites:
            if suite_name not in self.config["test_suites"]:
                print(f"⚠️  Unknown test suite: {suite_name}")
                continue
                
            print(f"\n📋 Running {suite_name.upper()} test suite...")
            suite_result = self._run_test_suite(suite_name)
            self.results[suite_name] = suite_result
            
            # Print immediate results
            self._print_suite_summary(suite_name, suite_result)
        
        self.end_time = datetime.now()
        
        # Generate comprehensive report
        final_report = self._generate_final_report()
        
        # Save reports
        self._save_reports(final_report)
        
        return final_report
    
    def _run_test_suite(self, suite_name: str) -> Dict[str, Any]:
        """Run a specific test suite and return results."""
        suite_config = self.config["test_suites"][suite_name]
        module_name = suite_config["module"]
        
        # Build pytest command
        pytest_args = [
            "-v",
            "--tb=short",
            f"--timeout={suite_config['timeout']}",
            "--timeout-method=thread",
        ]
        
        # Add markers if specified
        if suite_config.get("markers"):
            for marker in suite_config["markers"]:
                pytest_args.extend(["-m", marker])
        
        # Add reporting options
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if self.config["reporting"]["html_report"]:
            pytest_args.extend([
                "--html", f"test-reports/{suite_name}_{timestamp}.html",
                "--self-contained-html"
            ])
        
        if self.config["reporting"]["json_report"]:
            pytest_args.extend([
                "--json-report", 
                f"--json-report-file=test-reports/{suite_name}_{timestamp}.json"
            ])
        
        if self.config["reporting"]["junit_xml"]:
            pytest_args.extend([
                "--junit-xml", f"test-reports/{suite_name}_{timestamp}.xml"
            ])
        
        if self.config["reporting"]["coverage_report"]:
            pytest_args.extend([
                "--cov=app",
                f"--cov-report=html:test-reports/coverage_{suite_name}_{timestamp}",
                "--cov-report=term"
            ])
        
        # Add the test module
        pytest_args.append(f"{module_name}.py")
        
        # Ensure test reports directory exists
        os.makedirs("test-reports", exist_ok=True)
        
        # Run pytest
        start_time = time.time()
        
        try:
            result = pytest.main(pytest_args)
            end_time = time.time()
            
            return {
                "status": "completed",
                "exit_code": result,
                "duration": end_time - start_time,
                "start_time": datetime.fromtimestamp(start_time),
                "end_time": datetime.fromtimestamp(end_time),
                "critical": suite_config.get("critical", False),
                "success": result == 0
            }
            
        except Exception as e:
            end_time = time.time()
            
            return {
                "status": "error",
                "exit_code": -1,
                "duration": end_time - start_time,
                "start_time": datetime.fromtimestamp(start_time),
                "end_time": datetime.fromtimestamp(end_time),
                "critical": suite_config.get("critical", False),
                "success": False,
                "error": str(e)
            }
    
    def _print_suite_summary(self, suite_name: str, result: Dict[str, Any]):
        """Print summary for a completed test suite."""
        status_icon = "✅" if result["success"] else "❌"
        critical_text = " (CRITICAL)" if result["critical"] else ""
        
        print(f"{status_icon} {suite_name.upper()}{critical_text}")
        print(f"   Duration: {result['duration']:.1f}s")
        print(f"   Status: {result['status']}")
        
        if not result["success"]:
            print(f"   Exit Code: {result['exit_code']}")
            if "error" in result:
                print(f"   Error: {result['error']}")
    
    def _generate_final_report(self) -> Dict[str, Any]:
        """Generate comprehensive final report."""
        total_duration = (self.end_time - self.start_time).total_seconds()
        
        # Calculate overall metrics
        total_suites = len(self.results)
        successful_suites = sum(1 for r in self.results.values() if r["success"])
        failed_suites = total_suites - successful_suites
        
        critical_suites = [name for name, r in self.results.items() if r["critical"]]
        failed_critical_suites = [name for name, r in self.results.items() 
                                 if r["critical"] and not r["success"]]
        
        overall_success = len(failed_critical_suites) == 0
        success_rate = (successful_suites / total_suites * 100) if total_suites > 0 else 0
        
        # Generate performance metrics
        performance_metrics = self._generate_performance_metrics()
        
        # Generate data quality scorecard
        data_quality_scorecard = self._generate_data_quality_scorecard()
        
        report = {
            "metadata": {
                "test_run_id": f"validation_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "start_time": self.start_time.isoformat(),
                "end_time": self.end_time.isoformat(),
                "total_duration": total_duration,
                "framework_version": "1.0.0"
            },
            "summary": {
                "overall_success": overall_success,
                "success_rate": success_rate,
                "total_suites": total_suites,
                "successful_suites": successful_suites,
                "failed_suites": failed_suites,
                "critical_suites": len(critical_suites),
                "failed_critical_suites": len(failed_critical_suites)
            },
            "suite_results": self.results,
            "performance_metrics": performance_metrics,
            "data_quality_scorecard": data_quality_scorecard,
            "thresholds": {
                "met": self._check_thresholds(),
                "configured": self.config["thresholds"]
            },
            "artifacts": {
                "reports_generated": self._list_generated_reports(),
                "logs_location": "test-logs/",
                "coverage_location": "test-reports/coverage_*/"
            }
        }
        
        return report
    
    def _generate_performance_metrics(self) -> Dict[str, Any]:
        """Generate performance metrics from test results."""
        metrics = {
            "suite_durations": {},
            "overall_performance": {},
            "benchmarks": {}
        }
        
        # Suite duration metrics
        durations = []
        for suite_name, result in self.results.items():
            duration = result.get("duration", 0)
            metrics["suite_durations"][suite_name] = duration
            durations.append(duration)
        
        if durations:
            metrics["overall_performance"] = {
                "total_duration": sum(durations),
                "average_suite_duration": statistics.mean(durations),
                "max_suite_duration": max(durations),
                "min_suite_duration": min(durations)
            }
        
        # Try to load benchmark data from pytest-benchmark if available
        benchmark_files = list(Path("test-reports").glob("*benchmark*.json"))
        if benchmark_files:
            metrics["benchmarks"]["files_found"] = len(benchmark_files)
            metrics["benchmarks"]["latest_file"] = str(max(benchmark_files, key=os.path.getctime))
        
        return metrics
    
    def _generate_data_quality_scorecard(self) -> Dict[str, Any]:
        """Generate data quality scorecard."""
        scorecard = {
            "database_integrity": {"score": 0, "details": {}},
            "api_validation": {"score": 0, "details": {}},
            "sdv_pipeline": {"score": 0, "details": {}},
            "ui_integration": {"score": 0, "details": {}},
            "overall_score": 0
        }
        
        # Calculate scores based on test results
        total_score = 0
        scored_suites = 0
        
        for suite_name, result in self.results.items():
            if result["success"]:
                suite_score = 100
            elif result.get("critical", False):
                suite_score = 0  # Critical failures get 0
            else:
                suite_score = 50  # Non-critical failures get partial credit
            
            if suite_name in scorecard:
                scorecard[suite_name]["score"] = suite_score
                scorecard[suite_name]["details"] = {
                    "success": result["success"],
                    "duration": result["duration"],
                    "critical": result.get("critical", False)
                }
                
                total_score += suite_score
                scored_suites += 1
        
        if scored_suites > 0:
            scorecard["overall_score"] = total_score / scored_suites
        
        return scorecard
    
    def _check_thresholds(self) -> Dict[str, bool]:
        """Check if configured thresholds are met."""
        thresholds = self.config["thresholds"]
        checks = {}
        
        # Check success rate
        total_suites = len(self.results)
        successful_suites = sum(1 for r in self.results.values() if r["success"])
        success_rate = (successful_suites / total_suites * 100) if total_suites > 0 else 0
        
        checks["min_success_rate"] = success_rate >= thresholds["min_success_rate"]
        
        # Check total duration
        total_duration = (self.end_time - self.start_time).total_seconds()
        checks["max_test_duration"] = total_duration <= thresholds["max_test_duration"]
        
        # Additional checks can be added based on specific metrics
        
        return checks
    
    def _list_generated_reports(self) -> List[str]:
        """List all generated report files."""
        reports = []
        
        if os.path.exists("test-reports"):
            for file in os.listdir("test-reports"):
                if file.endswith(('.html', '.json', '.xml')):
                    reports.append(file)
        
        return sorted(reports)
    
    def _save_reports(self, report: Dict[str, Any]):
        """Save final reports to files."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save JSON report
        json_file = f"test-reports/comprehensive_report_{timestamp}.json"
        with open(json_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        # Save summary report
        summary_file = f"test-reports/summary_{timestamp}.txt"
        with open(summary_file, 'w') as f:
            self._write_summary_report(f, report)
        
        print(f"\n📊 Reports saved:")
        print(f"   Comprehensive: {json_file}")
        print(f"   Summary: {summary_file}")
    
    def _write_summary_report(self, file, report: Dict[str, Any]):
        """Write human-readable summary report."""
        file.write("COMPREHENSIVE VALIDATION TEST REPORT\n")
        file.write("=" * 50 + "\n\n")
        
        # Metadata
        file.write(f"Test Run ID: {report['metadata']['test_run_id']}\n")
        file.write(f"Start Time: {report['metadata']['start_time']}\n")
        file.write(f"End Time: {report['metadata']['end_time']}\n")
        file.write(f"Total Duration: {report['metadata']['total_duration']:.1f} seconds\n\n")
        
        # Summary
        summary = report['summary']
        status_icon = "✅ PASSED" if summary['overall_success'] else "❌ FAILED"
        file.write(f"OVERALL STATUS: {status_icon}\n")
        file.write(f"Success Rate: {summary['success_rate']:.1f}%\n")
        file.write(f"Total Suites: {summary['total_suites']}\n")
        file.write(f"Successful: {summary['successful_suites']}\n")
        file.write(f"Failed: {summary['failed_suites']}\n")
        file.write(f"Critical Failures: {summary['failed_critical_suites']}\n\n")
        
        # Suite Results
        file.write("SUITE RESULTS:\n")
        file.write("-" * 30 + "\n")
        for suite_name, result in report['suite_results'].items():
            status = "PASS" if result['success'] else "FAIL"
            critical = " (CRITICAL)" if result.get('critical', False) else ""
            file.write(f"{suite_name}: {status}{critical} ({result['duration']:.1f}s)\n")
        
        # Data Quality Scorecard
        file.write(f"\nDATA QUALITY SCORECARD:\n")
        file.write("-" * 30 + "\n")
        scorecard = report['data_quality_scorecard']
        file.write(f"Overall Score: {scorecard['overall_score']:.1f}/100\n")
        
        for suite, scores in scorecard.items():
            if suite != 'overall_score' and isinstance(scores, dict):
                file.write(f"{suite}: {scores['score']}/100\n")
        
        # Performance Metrics
        perf = report['performance_metrics']
        if 'overall_performance' in perf:
            file.write(f"\nPERFORMANCE METRICS:\n")
            file.write("-" * 30 + "\n")
            file.write(f"Total Duration: {perf['overall_performance']['total_duration']:.1f}s\n")
            file.write(f"Average Suite Duration: {perf['overall_performance']['average_suite_duration']:.1f}s\n")
            file.write(f"Slowest Suite: {perf['overall_performance']['max_suite_duration']:.1f}s\n")
        
        # Threshold Checks
        file.write(f"\nTHRESHOLD CHECKS:\n")
        file.write("-" * 30 + "\n")
        for check, passed in report['thresholds']['met'].items():
            status = "✅ PASS" if passed else "❌ FAIL"
            file.write(f"{check}: {status}\n")


def main():
    """Main entry point for running validation tests."""
    parser = argparse.ArgumentParser(description="Comprehensive Validation Test Runner")
    
    parser.add_argument(
        "--suites", 
        nargs="*", 
        help="Specific test suites to run (default: all)"
    )
    parser.add_argument(
        "--config", 
        help="Path to configuration file (JSON)"
    )
    parser.add_argument(
        "--output-dir", 
        default="test-reports",
        help="Output directory for reports"
    )
    parser.add_argument(
        "--ci", 
        action="store_true",
        help="Run in CI mode with appropriate exit codes"
    )
    
    args = parser.parse_args()
    
    # Load configuration
    config = None
    if args.config and os.path.exists(args.config):
        with open(args.config, 'r') as f:
            config = json.load(f)
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    # Run tests
    runner = ValidationTestRunner(config)
    report = runner.run_all_suites(args.suites)
    
    # Print final summary
    print("\n" + "=" * 80)
    print("🏁 COMPREHENSIVE VALIDATION TEST RUN COMPLETE")
    print("=" * 80)
    
    overall_success = report['summary']['overall_success']
    success_rate = report['summary']['success_rate']
    
    if overall_success:
        print("✅ ALL CRITICAL TESTS PASSED")
    else:
        print("❌ CRITICAL TEST FAILURES DETECTED")
    
    print(f"📊 Overall Success Rate: {success_rate:.1f}%")
    print(f"⏱️  Total Duration: {report['metadata']['total_duration']:.1f} seconds")
    print(f"🎯 Data Quality Score: {report['data_quality_scorecard']['overall_score']:.1f}/100")
    
    # Exit with appropriate code for CI
    if args.ci:
        exit_code = 0 if overall_success else 1
        print(f"\n🔧 CI Mode: Exiting with code {exit_code}")
        sys.exit(exit_code)


if __name__ == "__main__":
    main()
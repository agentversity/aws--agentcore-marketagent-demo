#!/usr/bin/env python3
"""
Check AgentCore Runtime Status and CloudWatch Logs
Helps diagnose runtime startup errors
"""

import boto3
import json
from pathlib import Path
from datetime import datetime, timedelta

def load_agent_arn():
    """Load the agent ARN from file"""
    arn_file = Path('.agent_arn')
    if not arn_file.exists():
        print("❌ No .agent_arn file found. Deploy the agent first.")
        return None
    
    with open(arn_file, 'r') as f:
        return f.read().strip()

def get_runtime_status(region='us-east-1'):
    """Get the runtime status"""
    try:
        client = boto3.client('bedrock-agentcore', region_name=region)
        
        # Try to get runtime info from ARN file
        arn = load_agent_arn()
        if not arn:
            return None
        
        # Extract runtime ID from ARN
        runtime_id = arn.split('/')[-1]
        
        print(f"📋 Runtime ID: {runtime_id}")
        print(f"📋 Runtime ARN: {arn}")
        print()
        
        # List all runtimes to find ours
        try:
            runtimes = client.list_runtimes()
            for runtime in runtimes.get('runtimes', []):
                if runtime.get('id') == runtime_id or runtime.get('arn') == arn:
                    print("✅ Runtime Found!")
                    print(f"   Status: {runtime.get('status', 'UNKNOWN')}")
                    print(f"   Created: {runtime.get('createdAt', 'UNKNOWN')}")
                    print(f"   Updated: {runtime.get('updatedAt', 'UNKNOWN')}")
                    return runtime
        except Exception as e:
            print(f"⚠️  Could not list runtimes: {e}")
        
        return None
        
    except Exception as e:
        print(f"❌ Error getting runtime status: {e}")
        return None

def get_cloudwatch_logs(region='us-east-1', lines=50):
    """Get recent CloudWatch logs"""
    try:
        arn = load_agent_arn()
        if not arn:
            return
        
        # Extract runtime ID from ARN
        runtime_id = arn.split('/')[-1]
        log_group = f"/aws/bedrock-agentcore/runtimes/{runtime_id}-DEFAULT"
        
        print(f"📊 CloudWatch Log Group: {log_group}")
        print()
        
        logs_client = boto3.client('logs', region_name=region)
        
        # Get log streams
        try:
            streams = logs_client.describe_log_streams(
                logGroupName=log_group,
                orderBy='LastEventTime',
                descending=True,
                limit=5
            )
            
            if not streams.get('logStreams'):
                print("⚠️  No log streams found. The runtime may not have started yet.")
                return
            
            print("📝 Recent Log Entries:")
            print("=" * 80)
            
            # Get events from the most recent stream
            for stream in streams['logStreams'][:1]:
                stream_name = stream['logStreamName']
                print(f"\n📋 Stream: {stream_name}")
                print("-" * 80)
                
                events = logs_client.get_log_events(
                    logGroupName=log_group,
                    logStreamName=stream_name,
                    limit=lines,
                    startFromHead=False
                )
                
                for event in reversed(events.get('events', [])):
                    timestamp = datetime.fromtimestamp(event['timestamp'] / 1000)
                    message = event['message']
                    print(f"[{timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {message}")
                
        except logs_client.exceptions.ResourceNotFoundException:
            print(f"⚠️  Log group not found: {log_group}")
            print("   This might mean:")
            print("   - The runtime hasn't started yet")
            print("   - The runtime failed before creating logs")
            print("   - Check if the runtime exists in the AWS Console")
        except Exception as e:
            print(f"❌ Error reading logs: {e}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    """Main diagnostic function"""
    print("🔍 AgentCore Runtime Diagnostic Tool")
    print("=" * 80)
    print()
    
    # Get runtime status
    runtime = get_runtime_status()
    print()
    
    # Get CloudWatch logs
    print("📊 Checking CloudWatch Logs...")
    print()
    get_cloudwatch_logs()
    
    print()
    print("=" * 80)
    print("💡 Common Issues:")
    print("   1. Import errors in agent code")
    print("   2. Missing dependencies in container")
    print("   3. Memory creation failures")
    print("   4. Model access not granted")
    print("   5. IAM permission issues")
    print()
    print("📋 To view logs in real-time:")
    print("   aws logs tail /aws/bedrock-agentcore/runtimes/{RUNTIME_ID}-DEFAULT --follow")
    print()

if __name__ == "__main__":
    main()


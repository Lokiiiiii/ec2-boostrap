# AWS Safety Rules

## EC2 Instance Management

### CRITICAL: Never Terminate Instances

**NEVER use `terminate-instances` command. Always use `stop-instances` instead.**

Termination permanently deletes:
- Instance storage
- Unsaved work
- Configuration changes
- Downloaded models
- Cloned repositories

### Correct Commands

❌ **NEVER DO THIS:**
```bash
aws ec2 terminate-instances --instance-ids i-xxxxx
```

✅ **ALWAYS DO THIS:**
```bash
aws ec2 stop-instances --instance-ids i-xxxxx
```

### When to Stop Instances

Stop instances when:
- Integration tests complete
- Development work is done for the day
- Instance is idle and incurring costs
- Switching to a different instance type

### When to Start Instances

Start stopped instances when:
- Resuming development work
- Running integration tests
- Accessing saved data/models

```bash
aws ec2 start-instances --instance-ids i-xxxxx
```

### Instance Lifecycle

1. **Launch** → Instance created with fresh state
2. **Stop** → Instance paused, data preserved, no compute charges
3. **Start** → Instance resumed from stopped state
4. **Terminate** → ❌ NEVER USE - Permanent deletion

### Cost Implications

- **Running**: Full compute + storage charges
- **Stopped**: Storage charges only (~$0.10/GB/month)
- **Terminated**: No charges, but data lost forever

### Integration Test Cleanup

The integration test fixture should be updated to **stop** instances, not terminate:

```python
# CORRECT
ec2_client.stop_instances(InstanceIds=[instance_id])
waiter = ec2_client.get_waiter('instance_stopped')
waiter.wait(InstanceIds=[instance_id])

# WRONG - NEVER DO THIS
# ec2_client.terminate_instances(InstanceIds=[instance_id])
```

## Summary

- ✅ Stop instances to preserve data
- ❌ Never terminate instances
- 💰 Stopped instances only cost storage fees
- 🔄 Stopped instances can be restarted anytime

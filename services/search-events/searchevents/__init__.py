"""KoreNet Search-Event Pipeline (launch-readiness Priority 5).

Read-only observability: records search activity and fans out the
SEARCH_QUERY -> SEARCH_RESULT | SEARCH_ERROR event chain to the EventBus and
audit topics. It performs no financial or state-changing execution.
"""

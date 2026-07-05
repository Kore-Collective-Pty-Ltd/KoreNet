"""Canonical contract for the KoreNet sovereign business suite.

Single source of truth for audit-namespace strings, event-action names, and
REST route prefixes shared across the HR, Workflow, Public-Transport Ticketing,
Intranet, and sovereign cross-integration modules. Every module imports these
constants so producers (HR/Workflow/Transit) and consumers (Intranet portal,
cross-integration orchestrator) never drift apart.
"""

from __future__ import annotations

# ?? Audit namespaces (passed as the ``module`` arg to persist_event /
#    project_events). One namespace per entity type so projected state dicts
#    keyed by entity_id never collide across types. ???????????????????????????

# HR � employees & org
HR_EMPLOYEE_NS = "hr_employee"
HR_DEPARTMENT_NS = "hr_department"
HR_POSITION_NS = "hr_position"
# HR � leave & attendance
HR_LEAVE_TYPE_NS = "hr_leave_type"
HR_LEAVE_REQUEST_NS = "hr_leave_request"
HR_ATTENDANCE_NS = "hr_attendance"
# HR � payroll & performance
HR_PAYROLL_RUN_NS = "hr_payroll_run"
HR_PERFORMANCE_NS = "hr_performance"

# Workflow � engine
WORKFLOW_DEFINITION_NS = "workflow_definition"
WORKFLOW_INSTANCE_NS = "workflow_instance"
# Workflow � tasks & approvals
WORKFLOW_TASK_NS = "workflow_task"
WORKFLOW_APPROVAL_NS = "workflow_approval"

# Transit � network
TRANSIT_STOP_NS = "transit_stop"
TRANSIT_ROUTE_NS = "transit_route"
TRANSIT_VEHICLE_NS = "transit_vehicle"
TRANSIT_SCHEDULE_NS = "transit_schedule"
# Transit � fares & ticketing
TRANSIT_FARE_NS = "transit_fare"
TRANSIT_PRODUCT_NS = "transit_product"
TRANSIT_TICKET_NS = "transit_ticket"
# Transit � passengers, wallet & trips
TRANSIT_PASSENGER_NS = "transit_passenger"
TRANSIT_WALLET_NS = "transit_wallet"
TRANSIT_TRIP_NS = "transit_trip"

# Intranet
INTRANET_ANNOUNCEMENT_NS = "intranet_announcement"
INTRANET_DOCUMENT_NS = "intranet_document"

# Sovereign cross-integration
SOVEREIGN_BUSINESS_NS = "sovereign_business"


# ?? Event-action names ????????????????????????????????????????????????????????
# HR employees & org
EMPLOYEE_CREATED = "EMPLOYEE_CREATED"
EMPLOYEE_UPDATED = "EMPLOYEE_UPDATED"
EMPLOYEE_TERMINATED = "EMPLOYEE_TERMINATED"
DEPARTMENT_CREATED = "DEPARTMENT_CREATED"
DEPARTMENT_UPDATED = "DEPARTMENT_UPDATED"
POSITION_CREATED = "POSITION_CREATED"
# HR leave & attendance
LEAVE_TYPE_CREATED = "LEAVE_TYPE_CREATED"
LEAVE_REQUEST_CREATED = "LEAVE_REQUEST_CREATED"
LEAVE_REQUEST_APPROVED = "LEAVE_REQUEST_APPROVED"
LEAVE_REQUEST_REJECTED = "LEAVE_REQUEST_REJECTED"
ATTENDANCE_CLOCK_IN = "ATTENDANCE_CLOCK_IN"
ATTENDANCE_CLOCK_OUT = "ATTENDANCE_CLOCK_OUT"
# HR payroll & performance
PAYROLL_RUN_CREATED = "PAYROLL_RUN_CREATED"
PAYROLL_RUN_ITEM_ADDED = "PAYROLL_RUN_ITEM_ADDED"
PAYROLL_RUN_FINALIZED = "PAYROLL_RUN_FINALIZED"
PERFORMANCE_REVIEW_CREATED = "PERFORMANCE_REVIEW_CREATED"
# Workflow engine
WORKFLOW_DEFINITION_CREATED = "WORKFLOW_DEFINITION_CREATED"
WORKFLOW_INSTANCE_CREATED = "WORKFLOW_INSTANCE_CREATED"
WORKFLOW_INSTANCE_TRANSITIONED = "WORKFLOW_INSTANCE_TRANSITIONED"
WORKFLOW_INSTANCE_COMPLETED = "WORKFLOW_INSTANCE_COMPLETED"
# Workflow tasks & approvals
TASK_CREATED = "TASK_CREATED"
TASK_CLAIMED = "TASK_CLAIMED"
TASK_COMPLETED = "TASK_COMPLETED"
TASK_REASSIGNED = "TASK_REASSIGNED"
APPROVAL_CREATED = "APPROVAL_CREATED"
APPROVAL_DECISION = "APPROVAL_DECISION"
# Transit network
STOP_CREATED = "STOP_CREATED"
ROUTE_CREATED = "ROUTE_CREATED"
VEHICLE_CREATED = "VEHICLE_CREATED"
SCHEDULE_CREATED = "SCHEDULE_CREATED"
# Transit ticketing
FARE_CREATED = "FARE_CREATED"
PRODUCT_CREATED = "PRODUCT_CREATED"
TICKET_PURCHASED = "TICKET_PURCHASED"
TICKET_VALIDATED = "TICKET_VALIDATED"
TICKET_REFUNDED = "TICKET_REFUNDED"
# Transit passengers / wallet / trips
PASSENGER_CREATED = "PASSENGER_CREATED"
WALLET_TOPUP = "WALLET_TOPUP"
WALLET_CHARGE = "WALLET_CHARGE"
TRIP_TAP_IN = "TRIP_TAP_IN"
TRIP_TAP_OUT = "TRIP_TAP_OUT"
# Intranet
ANNOUNCEMENT_PUBLISHED = "ANNOUNCEMENT_PUBLISHED"
ANNOUNCEMENT_PINNED = "ANNOUNCEMENT_PINNED"
ANNOUNCEMENT_ARCHIVED = "ANNOUNCEMENT_ARCHIVED"
DOCUMENT_PUBLISHED = "DOCUMENT_PUBLISHED"
# Sovereign cross-integration
INTEGRATION_ORCHESTRATED = "INTEGRATION_ORCHESTRATED"


# ?? REST route prefixes ????????????????????????????????????????????????????????
HR_PREFIX = "/api/v1/hr"
HR_LEAVE_PREFIX = "/api/v1/hr/leave"
HR_ATTENDANCE_PREFIX = "/api/v1/hr/attendance"
HR_PAYROLL_PREFIX = "/api/v1/hr/payroll"
HR_PERFORMANCE_PREFIX = "/api/v1/hr/performance"
WORKFLOW_PREFIX = "/api/v1/workflow"
WORKFLOW_TASKS_PREFIX = "/api/v1/workflow/tasks"
WORKFLOW_APPROVALS_PREFIX = "/api/v1/workflow/approvals"
TRANSIT_NETWORK_PREFIX = "/api/v1/transit/network"
TRANSIT_TICKETING_PREFIX = "/api/v1/transit/ticketing"
TRANSIT_PASSENGERS_PREFIX = "/api/v1/transit/passengers"
INTRANET_PREFIX = "/api/v1/intranet"
SOVEREIGN_BUSINESS_PREFIX = "/api/v1/sovereign/business"

# Status vocabularies (shared so dashboards/notifications agree)
TASK_STATUS_OPEN = "open"
TASK_STATUS_CLAIMED = "claimed"
TASK_STATUS_COMPLETED = "completed"
APPROVAL_STATUS_PENDING = "pending"
APPROVAL_STATUS_APPROVED = "approved"
APPROVAL_STATUS_REJECTED = "rejected"
LEAVE_STATUS_PENDING = "pending"
LEAVE_STATUS_APPROVED = "approved"
LEAVE_STATUS_REJECTED = "rejected"

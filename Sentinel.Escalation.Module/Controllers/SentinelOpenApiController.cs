using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;

namespace Sentinel.Escalation.Module.Controllers;

/// <summary>
/// API controller for serving OpenAPI 3.1 spec.
/// Implements GET /openapi/v1/sentinel.json
/// </summary>
[ApiController]
[Route("openapi/v1")]
public class SentinelOpenApiController : ControllerBase
{
        private readonly ILogger<SentinelOpenApiController> _logger;

        public SentinelOpenApiController(ILogger<SentinelOpenApiController> logger)
        {
            _logger = logger;
        }

    /// <summary>
    /// Get OpenAPI 3.1 specification for Sentinel API.
    /// </summary>
    [HttpGet("sentinel.json")]
    [Produces("application/json")]
    public IActionResult GetOpenApiSpec()
    {
        return Content(OpenApiSpec, "application/json");
    }

    private const string OpenApiSpec = @"{
  ""openapi"": ""3.1.0"",
  ""info"": {
    ""title"": ""Sentinel Escalation API"",
    ""version"": ""1.0.0"",
    ""description"": ""KoreNet Sentinel 6-tier escalation workflow API for transaction monitoring and compliance.""
  },
  ""servers"": [
    {
      ""url"": ""/""
    }
  ],
  ""paths"": {
    ""/sentinel/escalation/v1/case/action"": {
      ""post"": {
        ""operationId"": ""SentinelCaseAction"",
        ""summary"": ""Process a case action (escalation, closure, etc.)"",
        ""requestBody"": {
          ""required"": true,
          ""content"": {
            ""application/json"": {
              ""schema"": {
                ""$ref"": ""#/components/schemas/SentinelCaseActionRequest""
              }
            }
          }
        },
        ""responses"": {
          ""200"": {
            ""description"": ""OK"",
            ""content"": {
              ""application/json"": {
                ""schema"": {
                  ""$ref"": ""#/components/schemas/SentinelCaseActionResponse""
                }
              }
            }
          },
          ""400"": {
            ""description"": ""Validation error"",
            ""content"": {
              ""application/json"": {
                ""schema"": {
                  ""$ref"": ""#/components/schemas/ErrorResponse""
                }
              }
            }
          }
        }
      }
    },
    ""/sentinel/case/v1/{koreId}"": {
      ""get"": {
        ""operationId"": ""GetCase"",
        ""summary"": ""Get case details by KoreId"",
        ""parameters"": [
          {
            ""in"": ""path"",
            ""name"": ""koreId"",
            ""required"": true,
            ""schema"": {
              ""type"": ""string""
            }
          }
        ],
        ""responses"": {
          ""200"": {
            ""description"": ""OK"",
            ""content"": {
              ""application/json"": {
                ""schema"": {
                  ""$ref"": ""#/components/schemas/SentinelCaseDto""
                }
              }
            }
          },
          ""404"": {
            ""description"": ""Not found""
          }
        }
      }
    },
    ""/sentinel/dashboard/v1/view/{viewName}"": {
      ""get"": {
        ""operationId"": ""GetDashboardView"",
        ""summary"": ""Get dashboard view data"",
        ""parameters"": [
          {
            ""in"": ""path"",
            ""name"": ""viewName"",
            ""required"": true,
            ""schema"": {
              ""type"": ""string"",
              ""enum"": [""OpsCockpit"", ""BoardView"", ""RegulatorView""]
            }
          },
          {
            ""in"": ""query"",
            ""name"": ""page"",
            ""required"": false,
            ""schema"": {
              ""type"": ""integer"",
              ""minimum"": 1,
              ""default"": 1
            }
          },
          {
            ""in"": ""query"",
            ""name"": ""pageSize"",
            ""required"": false,
            ""schema"": {
              ""type"": ""integer"",
              ""minimum"": 1,
              ""maximum"": 500,
              ""default"": 50
            }
          }
        ],
        ""responses"": {
          ""200"": {
            ""description"": ""OK"",
            ""content"": {
              ""application/json"": {
                ""schema"": {
                  ""$ref"": ""#/components/schemas/DashboardViewResponse""
                }
              }
            }
          }
        }
      }
    },
    ""/sentinel/export/v1/view/{viewName}"": {
      ""post"": {
        ""operationId"": ""ExportDashboardView"",
        ""summary"": ""Export dashboard view to PDF or CSV"",
        ""parameters"": [
          {
            ""in"": ""path"",
            ""name"": ""viewName"",
            ""required"": true,
            ""schema"": {
              ""type"": ""string"",
              ""enum"": [""OpsCockpit"", ""BoardView"", ""RegulatorView""]
            }
          }
        ],
        ""requestBody"": {
          ""required"": true,
          ""content"": {
            ""application/json"": {
              ""schema"": {
                ""$ref"": ""#/components/schemas/ExportRequest""
              }
            }
          }
        },
        ""responses"": {
          ""200"": {
            ""description"": ""Export created"",
            ""content"": {
              ""application/json"": {
                ""schema"": {
                  ""$ref"": ""#/components/schemas/ExportResponse""
                }
              }
            }
          },
          ""403"": {
            ""description"": ""Forbidden (RegulatorView export-only rules or access control)""
          }
        }
      }
    },
    ""/sentinel/health"": {
      ""get"": {
        ""operationId"": ""Health"",
        ""summary"": ""Health check endpoint"",
        ""responses"": {
          ""200"": {
            ""description"": ""OK""
          }
        }
      }
    }
  },
  ""components"": {
    ""schemas"": {
      ""ActorType"": {
        ""type"": ""string"",
        ""enum"": [""SYSTEM"", ""HUMAN""]
      },
      ""TierActionType"": {
        ""type"": ""string"",
        ""enum"": [""ENTER_TIER"", ""CLOSE_CASE"", ""PREP_TIER5_REGULATORY_PACK"", ""MARK_READY_FOR_SUBMISSION"", ""ABORT_AND_ROLLBACK""]
      },
      ""AckStatus"": {
        ""type"": ""string"",
        ""enum"": [""ACK_RECEIVED"", ""ACK_MISSING"", ""ACK_PARTIAL"", ""ACK_REJECTED""]
      },
      ""ResponseClassification"": {
        ""type"": ""string"",
        ""enum"": [""CONFIRMED_DELAY"", ""COMPLIANCE_REVIEW"", ""UNEXPLAINED_NON_RESPONSE"", ""WRITTEN_REFUSAL""]
      },
      ""Materiality"": {
        ""type"": ""string"",
        ""enum"": [""LOW"", ""MEDIUM"", ""HIGH""]
      },
      ""SentinelState"": {
        ""type"": ""string"",
        ""enum"": [""CASE_OPEN"", ""TIER_0_OBSERVATION"", ""TIER_1_TECH_NUDGE"", ""TIER_2_OPS_ESCALATION"", ""TIER_3_COMPLIANCE_NOTICE"", ""TIER_4_EXEC_NOTICE"", ""TIER_5_REGULATORY_READY_DRAFT"", ""READY_FOR_SUBMISSION"", ""CLOSED_ACK_RECEIVED"", ""CLOSED_WRITTEN_POSITION"", ""CLOSED_REMEDIATED"", ""ABORTED_ROLLBACK"", ""ERROR_REQUIRES_HUMAN""]
      },
      ""HumanGateAck"": {
        ""type"": ""object"",
        ""properties"": {
          ""present"": { ""type"": ""boolean"" },
          ""actor"": { ""type"": [""string"", ""null""] },
          ""action"": { ""type"": [""string"", ""null""] },
          ""ack_timestamp_utc"": { ""type"": [""string"", ""null""], ""format"": ""date-time"" }
        },
        ""required"": [""present""]
      },
      ""HumanGate"": {
        ""type"": ""object"",
        ""properties"": {
          ""required"": { ""type"": ""boolean"" },
          ""mode"": { ""type"": ""string"", ""enum"": [""SINGLE_STEP""] },
          ""allowed_actors"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } },
          ""ack"": { ""$ref"": ""#/components/schemas/HumanGateAck"" }
        },
        ""required"": [""required"", ""mode"", ""allowed_actors"", ""ack""]
      },
      ""Actor"": {
        ""type"": ""object"",
        ""properties"": {
          ""type"": { ""$ref"": ""#/components/schemas/ActorType"" },
          ""email"": { ""type"": [""string"", ""null""] }
        },
        ""required"": [""type""]
      },
      ""Attachment"": {
        ""type"": ""object"",
        ""properties"": {
          ""name"": { ""type"": ""string"" },
          ""uri"": { ""type"": ""string"" },
          ""sha256"": { ""type"": ""string"", ""minLength"": 64, ""maxLength"": 64 }
        },
        ""required"": [""name"", ""uri"", ""sha256""]
      },
      ""Evidence"": {
        ""type"": ""object"",
        ""properties"": {
          ""absence_of_ack_proof"": { ""type"": ""string"" },
          ""uv_event_chain"": { ""type"": [""string"", ""null""] },
          ""lick_signature_hash"": { ""type"": [""string"", ""null""] },
          ""attachments"": { ""type"": ""array"", ""items"": { ""$ref"": ""#/components/schemas/Attachment"" } }
        },
        ""required"": [""absence_of_ack_proof""]
      },
      ""Case"": {
        ""type"": ""object"",
        ""properties"": {
          ""kore_id"": { ""type"": ""string"" },
          ""correlation_id"": { ""type"": ""string"" },
          ""uetr"": { ""type"": [""string"", ""null""] },
          ""bank"": { ""type"": ""string"" },
          ""swift_bic"": { ""type"": [""string"", ""null""] },
          ""channel"": { ""type"": ""string"" },
          ""amount"": { ""type"": ""number"" },
          ""currency"": { ""type"": ""string"", ""minLength"": 3, ""maxLength"": 3 },
          ""value_date"": { ""type"": ""string"", ""format"": ""date"" },
          ""posted_at_utc"": { ""type"": ""string"", ""format"": ""date-time"" },
          ""ledger_hash_sha256"": { ""type"": ""string"", ""minLength"": 64, ""maxLength"": 64 },
          ""posting_reference"": { ""type"": [""string"", ""null""] },
          ""ack_status"": { ""$ref"": ""#/components/schemas/AckStatus"" },
          ""ack_types_seen"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } },
          ""current_tier"": { ""type"": ""integer"", ""minimum"": 0, ""maximum"": 5 },
          ""current_state"": { ""$ref"": ""#/components/schemas/SentinelState"" },
          ""risk_flags"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } },
          ""last_response_classification"": { ""anyOf"": [{ ""$ref"": ""#/components/schemas/ResponseClassification"" }, { ""type"": ""null"" }] }
        },
        ""required"": [""kore_id"", ""correlation_id"", ""bank"", ""channel"", ""amount"", ""currency"", ""value_date"", ""posted_at_utc"", ""ledger_hash_sha256"", ""ack_status"", ""ack_types_seen"", ""current_tier"", ""current_state"", ""risk_flags""]
      },
      ""Action"": {
        ""type"": ""object"",
        ""properties"": {
          ""type"": { ""$ref"": ""#/components/schemas/TierActionType"" },
          ""target_tier"": { ""type"": ""integer"", ""minimum"": 0, ""maximum"": 5 },
          ""reason"": { ""type"": ""string"" },
          ""evidence"": { ""$ref"": ""#/components/schemas/Evidence"" }
        },
        ""required"": [""type"", ""reason""]
      },
      ""SentinelCaseActionRequest"": {
        ""type"": ""object"",
        ""properties"": {
          ""request_id"": { ""type"": ""string"" },
          ""timestamp_utc"": { ""type"": ""string"", ""format"": ""date-time"" },
          ""actor"": { ""$ref"": ""#/components/schemas/Actor"" },
          ""human_gate"": { ""$ref"": ""#/components/schemas/HumanGate"" },
          ""case"": { ""$ref"": ""#/components/schemas/Case"" },
          ""action"": { ""$ref"": ""#/components/schemas/Action"" },
          ""options"": {
            ""type"": ""object"",
            ""properties"": {
              ""dry_run"": { ""type"": ""boolean"", ""default"": false },
              ""generate_documents"": { ""type"": ""boolean"", ""default"": true },
              ""notify"": { ""type"": ""boolean"", ""default"": true }
            }
          }
        },
        ""required"": [""request_id"", ""timestamp_utc"", ""actor"", ""human_gate"", ""case"", ""action""]
      },
      ""Event"": {
        ""type"": ""object"",
        ""properties"": {
          ""event_id"": { ""type"": ""string"" },
          ""timestamp_utc"": { ""type"": ""string"", ""format"": ""date-time"" },
          ""tier"": { ""type"": ""integer"" },
          ""action"": { ""type"": ""string"" },
          ""outcome"": { ""type"": ""string"" },
          ""artifact_uri"": { ""type"": [""string"", ""null""] },
          ""hash"": { ""type"": [""string"", ""null""] }
        },
        ""required"": [""event_id"", ""timestamp_utc"", ""action"", ""outcome""]
      },
      ""SentinelCaseActionResponse"": {
        ""type"": ""object"",
        ""properties"": {
          ""ok"": { ""type"": ""boolean"" },
          ""case"": { ""$ref"": ""#/components/schemas/SentinelCaseDto"" },
          ""events"": { ""type"": ""array"", ""items"": { ""$ref"": ""#/components/schemas/Event"" } },
          ""errors"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } }
        },
        ""required"": [""ok"", ""events"", ""errors""]
      },
      ""SentinelCaseDto"": {
        ""type"": ""object"",
        ""properties"": {
          ""kore_id"": { ""type"": ""string"" },
          ""state"": { ""$ref"": ""#/components/schemas/SentinelState"" },
          ""tier"": { ""type"": ""integer"" },
          ""tier_entered_at_utc"": { ""type"": ""string"", ""format"": ""date-time"" },
          ""sla_deadline_at_utc"": { ""type"": ""string"", ""format"": ""date-time"" },
          ""next_action"": { ""type"": ""string"" },
          ""owner"": { ""type"": [""string"", ""null""] },
          ""evidence_pack_uris"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } },
          ""audit_hash_manifest_uri"": { ""type"": [""string"", ""null""] }
        },
        ""required"": [""kore_id"", ""state"", ""tier"", ""tier_entered_at_utc"", ""sla_deadline_at_utc"", ""next_action"", ""evidence_pack_uris""]
      },
      ""DashboardRow"": {
        ""type"": ""object"",
        ""additionalProperties"": true
      },
      ""DashboardViewResponse"": {
        ""type"": ""object"",
        ""properties"": {
          ""viewName"": { ""type"": ""string"" },
          ""page"": { ""type"": ""integer"" },
          ""pageSize"": { ""type"": ""integer"" },
          ""total"": { ""type"": ""integer"" },
          ""rows"": { ""type"": ""array"", ""items"": { ""$ref"": ""#/components/schemas/DashboardRow"" } }
        },
        ""required"": [""viewName"", ""page"", ""pageSize"", ""total"", ""rows""]
      },
      ""ExportFormat"": {
        ""type"": ""string"",
        ""enum"": [""PDF"", ""CSV""]
      },
      ""ExportRequest"": {
        ""type"": ""object"",
        ""properties"": {
          ""format"": { ""$ref"": ""#/components/schemas/ExportFormat"" },
          ""filters"": { ""type"": ""object"", ""additionalProperties"": true }
        },
        ""required"": [""format""]
      },
      ""ExportResponse"": {
        ""type"": ""object"",
        ""properties"": {
          ""export_id"": { ""type"": ""string"" },
          ""viewName"": { ""type"": ""string"" },
          ""format"": { ""$ref"": ""#/components/schemas/ExportFormat"" },
          ""uri"": { ""type"": ""string"" },
          ""sha256"": { ""type"": ""string"", ""minLength"": 64, ""maxLength"": 64 }
        },
        ""required"": [""export_id"", ""viewName"", ""format"", ""uri"", ""sha256""]
      },
      ""ErrorResponse"": {
        ""type"": ""object"",
        ""properties"": {
          ""error"": { ""type"": ""string"" },
          ""details"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } }
        },
        ""required"": [""error""]
      }
    }
  }
}";
}

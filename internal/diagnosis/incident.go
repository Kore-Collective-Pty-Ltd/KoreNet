package diagnosis

import "time"

type Incident struct {
	ID                 string                 `json:"id"`
	Timestamp          time.Time              `json:"timestamp"`
	Context            string                 `json:"context"`
	Cluster            string                 `json:"cluster"`
	Namespace          string                 `json:"namespace"`
	OwnerKind          string                 `json:"ownerKind"`
	OwnerName          string                 `json:"ownerName"`
	PodNames           []string               `json:"podNames"`
	ContainerNames     []string               `json:"containerNames"`
	NodeNames          []string               `json:"nodeNames,omitempty"`
	Severity           string                 `json:"severity"`
	Bucket             string                 `json:"bucket"`
	Confidence         int                    `json:"confidence"`
	Symptoms           []string               `json:"symptoms"`
	Evidence           Evidence               `json:"evidence"`
	RecommendedActions []string               `json:"recommendedActions"`
	PlannedActions     []string               `json:"plannedActions"`
	ActionsTaken       []string               `json:"actionsTaken"`
	BeforeState        map[string]interface{} `json:"beforeState"`
	AfterState         map[string]interface{} `json:"afterState"`
}

type Evidence struct {
	Events              []string               `json:"events"`
	PodDescribeSnippets []string               `json:"podDescribeSnippets"`
	LogSnippets         []string               `json:"logSnippets"`
	ControllerStatus    map[string]interface{} `json:"controllerStatus"`
}

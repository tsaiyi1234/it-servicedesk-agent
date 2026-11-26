package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"
)

// Priority 優先級
type Priority string

const (
	PriorityLow      Priority = "low"
	PriorityMedium   Priority = "medium"
	PriorityHigh     Priority = "high"
	PriorityCritical Priority = "critical"
)

// Category 類別
type Category string

const (
	CategoryHardware  Category = "hardware"
	CategorySoftware  Category = "software"
	CategoryNetwork   Category = "network"
	CategoryAccess    Category = "access"
	CategoryEmail     Category = "email"
	CategorySecurity  Category = "security"
	CategoryAccount   Category = "account"
	CategoryGeneral   Category = "general"
	CategoryOther     Category = "other"
)

// Status 狀態
type Status string

const (
	StatusOpen          Status = "open"
	StatusInProgress    Status = "in_progress"
	StatusPendingUser   Status = "pending_user"
	StatusPendingVendor Status = "pending_vendor"
	StatusResolved      Status = "resolved"
	StatusClosed        Status = "closed"
	StatusCancelled     Status = "cancelled"
)

// Ticket 工單結構
type Ticket struct {
	ID              string                 `json:"id"`
	TicketNumber    string                 `json:"ticket_number"`
	Title           string                 `json:"title"`
	Description     string                 `json:"description"`
	Status          string                 `json:"status"`
	Priority        string                 `json:"priority"`
	Category        string                 `json:"category"`
	Source          string                 `json:"source"`
	RequesterEmail  string                 `json:"requester_email"`
	RequesterName   *string                `json:"requester_name"`
	AssigneeEmail   *string                `json:"assignee_email"`
	Tags            []string               `json:"tags"`
	Metadata        map[string]interface{} `json:"metadata"`
	CreatedAt       string                 `json:"created_at"`
	UpdatedAt       string                 `json:"updated_at"`
	ResolvedAt      *string                `json:"resolved_at"`
	ClosedAt        *string                `json:"closed_at"`
}

// TicketListResponse 列表回應
type TicketListResponse struct {
	Tickets    []Ticket `json:"tickets"`
	Total      int      `json:"total"`
	Page       int      `json:"page"`
	PageSize   int      `json:"page_size"`
	TotalPages int      `json:"total_pages"`
}

// CreateTicketRequest 建單請求
type CreateTicketRequest struct {
	Title           string                 `json:"title"`
	Description     string                 `json:"description"`
	RequesterEmail  string                 `json:"requester_email"`
	RequesterName   *string                `json:"requester_name,omitempty"`
	Priority        Priority               `json:"priority"`
	Category        Category               `json:"category"`
	AssigneeEmail   *string                `json:"assignee_email,omitempty"`
	Tags            []string               `json:"tags,omitempty"`
	Metadata        map[string]interface{} `json:"metadata,omitempty"`
}

// UpdateTicketRequest 更新請求
type UpdateTicketRequest struct {
	Status        *Status  `json:"status,omitempty"`
	Priority      *Priority `json:"priority,omitempty"`
	Category      *Category `json:"category,omitempty"`
	AssigneeEmail *string  `json:"assignee_email,omitempty"`
	Resolution    *string  `json:"resolution,omitempty"`
	Tags          []string `json:"tags,omitempty"`
}

// CommentRequest 新增備註請求
type CommentRequest struct {
	Comment     string `json:"comment"`
	AuthorEmail string `json:"author_email"`
	Internal    bool   `json:"internal"`
}

// Client ServiceDesk API 客戶端
type Client struct {
	baseURL  string
	apiKey   string
	httpClient *http.Client
}

// NewClient 建立新客戶端
func NewClient(baseURL, apiKey string) *Client {
	if baseURL == "" {
		baseURL = "http://localhost:8083"
	}
	return &Client{
		baseURL: baseURL,
		apiKey:  apiKey,
		httpClient: &http.Client{
			Timeout: 30 * time.Second,
		},
	}
}

// doRequest 通用請求方法
func (c *Client) doRequest(ctx context.Context, method, path string, body interface{}, result interface{}) error {
	var reqBody io.Reader
	if body != nil {
		jsonData, err := json.Marshal(body)
		if err != nil {
			return err
		}
		reqBody = bytes.NewBuffer(jsonData)
	}

	req, err := http.NewRequestWithContext(ctx, method, c.baseURL+path, reqBody)
	if err != nil {
		return err
	}

	req.Header.Set("Authorization", "Bearer "+c.apiKey)
	req.Header.Set("Content-Type", "application/json")

	resp, err := c.httpClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	respBody, err := io.ReadAll(resp.Body)
	if err != nil {
		return err
	}

	if resp.StatusCode >= 400 {
		return fmt.Errorf("API error: %d - %s", resp.StatusCode, string(respBody))
	}

	if result != nil {
		return json.Unmarshal(respBody, result)
	}
	return nil
}

// HealthCheck 健康檢查
func (c *Client) HealthCheck(ctx context.Context) (map[string]interface{}, error) {
	var result map[string]interface{}
	err := c.doRequest(ctx, "GET", "/health", nil, &result)
	return result, err
}

// CreateTicket 建立工單
func (c *Client) CreateTicket(ctx context.Context, req CreateTicketRequest) (*Ticket, error) {
	var ticket Ticket
	err := c.doRequest(ctx, "POST", "/api/v1/tickets", req, &ticket)
	return &ticket, err
}

// GetTicket 取得工單
func (c *Client) GetTicket(ctx context.Context, ticketID string) (*Ticket, error) {
	var ticket Ticket
	err := c.doRequest(ctx, "GET", "/api/v1/tickets/"+ticketID, nil, &ticket)
	return &ticket, err
}

// GetTicketByNumber 透過工單號取得工單
func (c *Client) GetTicketByNumber(ctx context.Context, ticketNumber string) (*Ticket, error) {
	var ticket Ticket
	err := c.doRequest(ctx, "GET", "/api/v1/tickets/number/"+url.PathEscape(ticketNumber), nil, &ticket)
	return &ticket, err
}

// UpdateTicket 更新工單
func (c *Client) UpdateTicket(ctx context.Context, ticketID string, req UpdateTicketRequest) (*Ticket, error) {
	var ticket Ticket
	err := c.doRequest(ctx, "PATCH", "/api/v1/tickets/"+ticketID, req, &ticket)
	return &ticket, err
}

// ListTickets 列出工單
func (c *Client) ListTickets(ctx context.Context, params map[string]string) (*TicketListResponse, error) {
	var result TicketListResponse
	
	// 建立查詢參數
	query := url.Values{}
	for k, v := range params {
		query.Set(k, v)
	}
	path := "/api/v1/tickets"
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	
	err := c.doRequest(ctx, "GET", path, nil, &result)
	return &result, err
}

// AddComment 新增備註
func (c *Client) AddComment(ctx context.Context, ticketID string, req CommentRequest) (map[string]interface{}, error) {
	var result map[string]interface{}
	err := c.doRequest(ctx, "POST", "/api/v1/tickets/"+ticketID+"/comments", req, &result)
	return result, err
}

// GetTicketHistory 取得工單歷史
func (c *Client) GetTicketHistory(ctx context.Context, ticketID string) ([]map[string]interface{}, error) {
	var result []map[string]interface{}
	err := c.doRequest(ctx, "GET", "/api/v1/tickets/"+ticketID+"/history", nil, &result)
	return result, err
}

// GetTicketComments 取得工單備註
func (c *Client) GetTicketComments(ctx context.Context, ticketID string) ([]map[string]interface{}, error) {
	var result []map[string]interface{}
	err := c.doRequest(ctx, "GET", "/api/v1/tickets/"+ticketID+"/comments", nil, &result)
	return result, err
}

// ==================== 使用範例 ====================

func main() {
	ctx := context.Background()
	client := NewClient("http://localhost:8083", "test-api-key")

	// 健康檢查
	health, err := client.HealthCheck(ctx)
	if err != nil {
		fmt.Printf("Health check failed: %v\n", err)
	} else {
		fmt.Printf("Health: %v\n", health)
	}

	// 建立工單（監控告警範例）
	desc := "[監控告警] CPU 使用率超過 90%\n伺服器: web-01\n時間: 2026-11-25 14:30\n當前 CPU: 94%"
	requester := "monitoring@xbria.com"
	tags := []string{"monitoring", "cpu", "auto-generated"}
	metadata := map[string]interface{}{
		"host": "web-01",
		"metric": "cpu_usage",
		"value": 94,
	}

	ticket, err := client.CreateTicket(ctx, CreateTicketRequest{
		Title:          "[監控告警] CPU 使用率超過 90%",
		Description:    desc,
		RequesterEmail: requester,
		Priority:       PriorityHigh,
		Category:       CategoryHardware,
		Tags:           tags,
		Metadata:       metadata,
	})
	if err != nil {
		fmt.Printf("Create ticket failed: %v\n", err)
		return
	}
	fmt.Printf("建立工單: %s - %s\n", ticket.TicketNumber, ticket.Title)

	// 更新狀態
	assignedTo := "ops@xbria.com"
	newStatus := StatusInProgress
	updated, err := client.UpdateTicket(ctx, ticket.ID, UpdateTicketRequest{
		Status:        &newStatus,
		AssigneeEmail: &assignedTo,
	})
	if err != nil {
		fmt.Printf("Update ticket failed: %v\n", err)
	} else {
		fmt.Printf("更新狀態: %s\n", updated.Status)
	}

	// 新增備註
	_, err = client.AddComment(ctx, ticket.ID, CommentRequest{
		Comment:     "已登入伺服器排查，發現 java 進程佔用 85% CPU，正在分析 heap dump",
		AuthorEmail: "ops@xbria.com",
	})
	if err != nil {
		fmt.Printf("Add comment failed: %v\n", err)
	}

	// 列出高優先級待處理工單
	listParams := map[string]string{
		"status":       string(StatusOpen),
		"priority":     string(PriorityHigh),
		"page":         "1",
		"page_size":    "10",
		"sort_by":      "created_at",
		"sort_order":   "desc",
	}
	result, err := client.ListTickets(ctx, listParams)
	if err != nil {
		fmt.Printf("List tickets failed: %v\n", err)
	} else {
		fmt.Printf("高優先級待處理工單: %d 筆\n", result.Total)
		for _, t := range result.Tickets {
			fmt.Printf("  - %s: %s\n", t.TicketNumber, t.Title)
		}
	}
}
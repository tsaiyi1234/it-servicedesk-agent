/**
 * IT ServiceDesk Mock API - Node.js/TypeScript Client
 * 用於外部系統整合
 */

import axios, { AxiosInstance, AxiosRequestConfig } from 'axios';

// ==================== 型別定義 ====================

export type Priority = 'low' | 'medium' | 'high' | 'critical';
export type Category = 'hardware' | 'software' | 'network' | 'access' | 'email' | 'security' | 'account' | 'general' | 'other';
export type Status = 'open' | 'in_progress' | 'pending_user' | 'pending_vendor' | 'resolved' | 'closed' | 'cancelled';

export interface Ticket {
  id: string;
  ticket_number: string;
  title: string;
  description: string;
  status: Status;
  priority: Priority;
  category: Category;
  source: string;
  requester_email: string;
  requester_name: string | null;
  assignee_email: string | null;
  tags: string[];
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  closed_at: string | null;
}

export interface TicketListResponse {
  tickets: Ticket[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CreateTicketRequest {
  title: string;
  description: string;
  requester_email: string;
  requester_name?: string;
  priority: Priority;
  category: Category;
  assignee_email?: string;
  tags?: string[];
  metadata?: Record<string, unknown>;
}

export interface UpdateTicketRequest {
  status?: Status;
  priority?: Priority;
  category?: Category;
  assignee_email?: string;
  resolution?: string;
  tags?: string[];
}

export interface CommentRequest {
  comment: string;
  author_email: string;
  internal?: boolean;
}

export interface HealthResponse {
  status: string;
  timestamp: string;
  version: string;
}

// ==================== 客戶端類別 ====================

export class ServiceDeskClient {
  private client: AxiosInstance;

  constructor(
    baseURL: string = 'http://localhost:8083',
    apiKey: string = 'test-api-key',
    timeout: number = 30000
  ) {
    this.client = axios.create({
      baseURL,
      timeout,
      headers: {
        'Authorization': `Bearer ${apiKey}`,
        'Content-Type': 'application/json',
      },
    });
  }

  // ==================== 核心方法 ====================

  /** 健康檢查 */
  async healthCheck(): Promise<HealthResponse> {
    const { data } = await this.client.get('/health');
    return data;
  }

  /** 建立工單 */
  async createTicket(req: CreateTicketRequest): Promise<Ticket> {
    const { data } = await this.client.post<Ticket>('/api/v1/tickets', req);
    return data;
  }

  /** 取得工單（依 ID） */
  async getTicket(ticketId: string): Promise<Ticket> {
    const { data } = await this.client.get<Ticket>(`/api/v1/tickets/${ticketId}`);
    return data;
  }

  /** 取得工單（依工單號） */
  async getTicketByNumber(ticketNumber: string): Promise<Ticket> {
    const { data } = await this.client.get<Ticket>(`/api/v1/tickets/number/${encodeURIComponent(ticketNumber)}`);
    return data;
  }

  /** 更新工單 */
  async updateTicket(ticketId: string, req: UpdateTicketRequest): Promise<Ticket> {
    const { data } = await this.client.patch<Ticket>(`/api/v1/tickets/${ticketId}`, req);
    return data;
  }

  /** 列出工單 */
  async listTickets(params: {
    page?: number;
    page_size?: number;
    status?: Status;
    priority?: Priority;
    category?: Category;
    assignee_email?: string;
    requester_email?: string;
    search_query?: string;
    sort_by?: string;
    sort_order?: 'asc' | 'desc';
  } = {}): Promise<TicketListResponse> {
    const { data } = await this.client.get<TicketListResponse>('/api/v1/tickets', { params });
    return data;
  }

  /** 新增備註 */
  async addComment(ticketId: string, req: CommentRequest): Promise<Record<string, unknown>> {
    const { data } = await this.client.post(`/api/v1/tickets/${ticketId}/comments`, req);
    return data;
  }

  /** 取得工單歷史 */
  async getTicketHistory(ticketId: string): Promise<Array<Record<string, unknown>>> {
    const { data } = await this.client.get(`/api/v1/tickets/${ticketId}/history`);
    return data;
  }

  /** 取得工單備註 */
  async getTicketComments(ticketId: string): Promise<Array<Record<string, unknown>>> {
    const { data } = await this.client.get(`/api/v1/tickets/${ticketId}/comments`);
    return data;
  }
}

// ==================== 便利函數 ====================

/** 快速建單（監控告警專用） */
export async function createMonitoringTicket(
  client: ServiceDeskClient,
  params: {
    title: string;
    description: string;
    host: string;
    metric: string;
    value: number;
    severity: 'warning' | 'critical';
    requesterEmail?: string;
  }
): Promise<Ticket> {
  const priority: Priority = params.severity === 'critical' ? 'critical' : 'high';
  return client.createTicket({
    title: `[監控告警] ${params.title}`,
    description: `${params.description}\n\n主機: ${params.host}\n指標: ${params.metric}\n數值: ${params.value}\n嚴重度: ${params.severity}`,
    requester_email: params.requesterEmail || 'monitoring@xbria.com',
    requester_name: '監控系統',
    priority,
    category: 'hardware',
    tags: ['monitoring', params.metric, 'auto-generated', params.severity],
    metadata: {
      host: params.host,
      metric: params.metric,
      value: params.value,
      severity: params.severity,
    },
  });
}

/** 快速建單（郵件轉單專用） */
export async function createEmailTicket(
  client: ServiceDeskClient,
  params: {
    subject: string;
    body: string;
    from: string;
    priority?: Priority;
    category?: Category;
  }
): Promise<Ticket> {
  return client.createTicket({
    title: `[郵件轉單] ${params.subject}`,
    description: `來源：郵件轉單\n寄件者：${params.from}\n\n內容：\n${params.body}`,
    requester_email: params.from,
    priority: params.priority || 'medium',
    category: params.category || 'general',
    tags: ['email', 'auto-generated'],
    metadata: {
      source: 'email',
      original_subject: params.subject,
    },
  });
}

// ==================== 使用範例 ====================

async function demo() {
  const client = new ServiceDeskClient();

  try {
    // 健康檢查
    const health = await client.healthCheck();
    console.log('Health:', health);

    // 建立監控告警工單
    const ticket = await createMonitoringTicket(client, {
      title: 'CPU 使用率超過 90%',
      description: '伺服器 web-01 CPU 連續 5 分鐘超過 90%',
      host: 'web-01',
      metric: 'cpu_usage',
      value: 94,
      severity: 'critical',
    });
    console.log(`建立工單: ${ticket.ticket_number} - ${ticket.title}`);

    // 更新狀態
    const updated = await client.updateTicket(ticket.id, {
      status: 'in_progress',
      assignee_email: 'ops@xbria.com',
    });
    console.log(`更新狀態: ${updated.status}`);

    // 新增備註
    await client.addComment(ticket.id, {
      comment: '已登入伺服器排查，發現 java 進程佔用 85% CPU，正在分析 heap dump',
      author_email: 'ops@xbria.com',
    });

    // 列出高優先級待處理工單
    const result = await client.listTickets({
      status: 'open',
      priority: 'high',
      page: 1,
      page_size: 10,
    });
    console.log(`高優先級待處理工單: ${result.total} 筆`);
    result.tickets.forEach(t => {
      console.log(`  - ${t.ticket_number}: ${t.title}`);
    });

  } catch (error) {
    if (axios.isAxiosError(error)) {
      console.error('API Error:', error.response?.status, error.response?.data);
    } else {
      console.error('Error:', error);
    }
  }
}

// 執行範例
if (require.main === module) {
  demo();
}

export default ServiceDeskClient;
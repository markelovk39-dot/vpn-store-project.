/**
 * API client with Telegram initData authentication.
 * Sends X-Telegram-Init-Data header with every request.
 */

// Production: relative path works when served from same origin
// Development: use VITE_API_URL env variable  
const API_BASE = import.meta.env.VITE_API_URL
    ? `${import.meta.env.VITE_API_URL}/api/v1`
    : '/api/v1'

class ApiClient {
    private initData: string = ''
    private token: string = ''

    setInitData(initData: string) {
        this.initData = initData
    }

    setToken(token: string) {
        this.token = token
        localStorage.setItem('vpn_token', token)
    }

    getToken(): string {
        if (!this.token) {
            this.token = localStorage.getItem('vpn_token') || ''
        }
        return this.token
    }

    private async request<T>(
        endpoint: string,
        options: RequestInit = {}
    ): Promise<T> {
        const headers: Record<string, string> = {
            'Content-Type': 'application/json',
            'bypass-tunnel-reminder': 'true', // Localtunnel bypass
            ...(options.headers as Record<string, string>),
        }

        // Add Telegram initData header
        if (this.initData) {
            headers['X-Telegram-Init-Data'] = this.initData
        }

        // Add Authorization header
        const token = this.getToken()
        if (token) {
            headers['Authorization'] = `Bearer ${token}`
        }

        const response = await fetch(`${API_BASE}${endpoint}`, {
            ...options,
            headers,
        })

        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Unknown error' }))
            throw new Error(error.detail || `HTTP ${response.status}`)
        }

        return response.json()
    }

    // Auth
    async login(initData: string) {
        const response = await this.request<{
            access_token: string
            user: { id: number; username: string; first_name: string }
        }>('/auth/login', {
            method: 'POST',
            body: JSON.stringify({ init_data: initData }),
        })
        this.setToken(response.access_token)
        return response
    }

    // Keys
    async getKeys() {
        return this.request<{
            keys: Array<{
                id: string
                name: string
                protocol: string
                is_active: boolean
                traffic_used: number
                traffic_limit: number | null
                expires_at: string | null
                created_at: string
            }>
            total: number
        }>('/keys')
    }

    async createKey(name: string, durationDays: number = 30) {
        return this.request<{
            id: string
            name: string
            is_active: boolean
        }>('/keys', {
            method: 'POST',
            body: JSON.stringify({
                name,
                duration_days: durationDays,
            }),
        })
    }

    async getKeyConfig(keyId: string, format: string = 'uri') {
        return this.request<{
            key_id: string
            config: { uri?: string; json?: object; yaml?: string }
        }>(`/keys/${keyId}/config?format=${format}`)
    }

    // Payments
    async createPayment(vpnKeyId: string, amount: number) {
        return this.request<{
            order_id: string
            payment_url: string
            sbp_url: string
        }>('/payments/create', {
            method: 'POST',
            body: JSON.stringify({
                vpn_key_id: vpnKeyId,
                amount: amount,
            }),
        })
    }

    async getPayments() {
        return this.request<{
            orders: Array<{
                id: string
                amount: string
                status: string
                created_at: string
            }>
        }>('/payments')
    }
}

export const api = new ApiClient()

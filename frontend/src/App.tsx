/**
 * Main App component.
 * Home screen with "Buy VPN" button and keys list.
 */

import { useEffect, useState } from 'react'
import { useTelegram } from './context/TelegramContext'
import { api } from './api/client'

interface VPNKey {
    id: string
    name: string
    protocol: string
    is_active: boolean
    traffic_used: number
    traffic_limit: number | null
    expires_at: string | null
    created_at: string
}

function App() {
    const { user, initData, isReady, webApp } = useTelegram()
    const [keys, setKeys] = useState<VPNKey[]>([])
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const [isLoggedIn, setIsLoggedIn] = useState(false)

    // Initialize: login and fetch keys
    useEffect(() => {
        if (!isReady) return

        const init = async () => {
            try {
                // Set initData for API client
                if (initData) {
                    api.setInitData(initData)
                    // Login via Telegram
                    await api.login(initData)
                }
                setIsLoggedIn(true)

                // Fetch keys
                const response = await api.getKeys()
                setKeys(response.keys)
            } catch (err) {
                setError(err instanceof Error ? err.message : 'Failed to load')
            } finally {
                setLoading(false)
            }
        }

        init()
    }, [isReady, initData])

    // Setup MainButton for purchase
    useEffect(() => {
        if (!webApp?.MainButton) return

        const mainButton = webApp.MainButton
        mainButton.setText('🛒 Купить VPN')
        mainButton.show()
        mainButton.enable()

        const handleClick = async () => {
            try {
                // Create key
                const key = await api.createKey('Мой VPN', 30)

                // Create payment (299 RUB)
                const payment = await api.createPayment(key.id, 299)

                // Open payment URL
                window.open(payment.sbp_url, '_blank')

                // Refresh keys
                const response = await api.getKeys()
                setKeys(response.keys)
            } catch (err) {
                setError(err instanceof Error ? err.message : 'Payment failed')
            }
        }

        mainButton.onClick(handleClick)
        return () => mainButton.offClick(handleClick)
    }, [webApp])

    const getKeyStatus = (key: VPNKey) => {
        if (!key.is_active) return { class: 'inactive', text: 'Не оплачен' }
        if (key.expires_at && new Date(key.expires_at) < new Date()) {
            return { class: 'expired', text: 'Истёк' }
        }
        return { class: 'active', text: 'Активен' }
    }

    const handleCopyConfig = async (keyId: string) => {
        try {
            const response = await api.getKeyConfig(keyId, 'uri')
            if (response.config.uri) {
                await navigator.clipboard.writeText(response.config.uri)
                alert('Ссылка скопирована!')
            }
        } catch (err) {
            setError('Ключ не активен')
        }
    }

    if (!isReady || loading) {
        return (
            <div className="app">
                <div className="container">
                    <div className="loading">
                        <div className="spinner"></div>
                    </div>
                </div>
            </div>
        )
    }

    return (
        <div className="app">
            <div className="container">
                {/* Header */}
                <h1>🔐 VPN Store</h1>
                {user && (
                    <p style={{ color: 'var(--tg-theme-hint-color)', marginBottom: '24px' }}>
                        Привет, {user.first_name}!
                    </p>
                )}

                {/* Error */}
                {error && (
                    <div className="card" style={{ backgroundColor: 'var(--color-error)', color: 'white' }}>
                        {error}
                    </div>
                )}

                {/* Keys list */}
                <h2>Мои ключи</h2>

                {keys.length === 0 ? (
                    <div className="empty-state">
                        <p>У вас пока нет VPN-ключей</p>
                        <p>Нажмите кнопку ниже, чтобы купить</p>
                    </div>
                ) : (
                    <ul className="key-list">
                        {keys.map(key => {
                            const status = getKeyStatus(key)
                            return (
                                <li key={key.id} className="key-item">
                                    <div>
                                        <div className="key-name">{key.name}</div>
                                        <div style={{ fontSize: '12px', color: 'var(--tg-theme-hint-color)' }}>
                                            {key.protocol.toUpperCase()}
                                        </div>
                                    </div>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                        <span className={`key-status ${status.class}`}>
                                            {status.text}
                                        </span>
                                        {key.is_active && (
                                            <button
                                                className="btn btn-secondary"
                                                style={{ width: 'auto', padding: '8px 12px', fontSize: '14px' }}
                                                onClick={() => handleCopyConfig(key.id)}
                                            >
                                                📋
                                            </button>
                                        )}
                                    </div>
                                </li>
                            )
                        })}
                    </ul>
                )}

                {/* Buy button (for desktop testing) */}
                {!webApp && (
                    <button
                        className="btn btn-primary"
                        style={{ marginTop: '24px' }}
                        onClick={async () => {
                            try {
                                const key = await api.createKey('Мой VPN', 30)
                                const payment = await api.createPayment(key.id, 299)
                                window.open(payment.sbp_url, '_blank')
                                const response = await api.getKeys()
                                setKeys(response.keys)
                            } catch (err) {
                                setError(err instanceof Error ? err.message : 'Error')
                            }
                        }}
                    >
                        🛒 Купить VPN — 299 ₽
                    </button>
                )}
            </div>
        </div>
    )
}

export default App

/**
 * Telegram WebApp context for React.
 * Provides access to Telegram.WebApp API and initData.
 */

import React, { createContext, useContext, useEffect, useState } from 'react'

// Telegram WebApp types
interface TelegramUser {
    id: number
    first_name: string
    last_name?: string
    username?: string
    language_code?: string
    is_premium?: boolean
}

interface TelegramWebApp {
    initData: string
    initDataUnsafe: {
        user?: TelegramUser
        auth_date?: number
        hash?: string
    }
    colorScheme: 'light' | 'dark'
    themeParams: Record<string, string>
    ready: () => void
    expand: () => void
    close: () => void
    MainButton: {
        text: string
        color: string
        textColor: string
        isVisible: boolean
        isActive: boolean
        show: () => void
        hide: () => void
        onClick: (callback: () => void) => void
        offClick: (callback: () => void) => void
        setText: (text: string) => void
        enable: () => void
        disable: () => void
    }
}

declare global {
    interface Window {
        Telegram?: {
            WebApp: TelegramWebApp
        }
    }
}

interface TelegramContextType {
    webApp: TelegramWebApp | null
    user: TelegramUser | null
    initData: string
    isReady: boolean
    colorScheme: 'light' | 'dark'
}

const TelegramContext = createContext<TelegramContextType>({
    webApp: null,
    user: null,
    initData: '',
    isReady: false,
    colorScheme: 'light',
})

export const useTelegram = () => useContext(TelegramContext)

export const TelegramProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
    const [webApp, setWebApp] = useState<TelegramWebApp | null>(null)
    const [isReady, setIsReady] = useState(false)

    useEffect(() => {
        const tg = window.Telegram?.WebApp

        if (tg) {
            setWebApp(tg)
            tg.ready()
            tg.expand()
            setIsReady(true)
        } else {
            // Development mode without Telegram
            console.warn('Telegram WebApp not available. Running in dev mode.')
            setIsReady(true)
        }
    }, [])

    const value: TelegramContextType = {
        webApp,
        user: webApp?.initDataUnsafe?.user || null,
        initData: webApp?.initData || '',
        isReady,
        colorScheme: webApp?.colorScheme || 'light',
    }

    return (
        <TelegramContext.Provider value={value}>
            {children}
        </TelegramContext.Provider>
    )
}

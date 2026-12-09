import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import api from '../api/axios'

function SocialAuthCallback() {
    const [searchParams] = useSearchParams()
    const navigate = useNavigate()
    const started = useRef(false)
    const [error, setError] = useState('')

    useEffect(() => {
        if (started.current) return
        started.current = true

        const code = searchParams.get('code')
        if (!code) {
            setError('Google sign-in code is missing or expired.')
            return
        }

        const exchangeCode = async () => {
            try {
                const response = await api.post('auth/social-login-exchange/', { code })
                localStorage.setItem('access_token', response.data.access)
                localStorage.setItem('refresh_token', response.data.refresh)
                navigate('/dashboard', { replace: true })
            } catch (requestError) {
                setError(
                    requestError.response?.data?.detail ||
                    'Google sign-in could not be completed. Please try again.'
                )
            }
        }

        exchangeCode()
    }, [navigate, searchParams])

    return (
        <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4">
            <div className="w-full max-w-md rounded-2xl bg-white p-8 text-center shadow-2xl">
                {error ? (
                    <>
                        <h1 className="text-xl font-bold text-slate-900">Sign-in failed</h1>
                        <p className="mt-3 text-sm text-red-600">{error}</p>
                        <Link
                            to="/login"
                            className="mt-6 inline-flex rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700"
                        >
                            Back to Login
                        </Link>
                    </>
                ) : (
                    <>
                        <div className="mx-auto h-9 w-9 animate-spin rounded-full border-4 border-blue-100 border-t-blue-600" />
                        <h1 className="mt-5 text-xl font-bold text-slate-900">Signing you in</h1>
                        <p className="mt-2 text-sm text-slate-500">Please wait while we securely connect your WorkSphere account.</p>
                    </>
                )}
            </div>
        </div>
    )
}

export default SocialAuthCallback

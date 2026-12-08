import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Mail, ShieldCheck } from 'lucide-react'
import api from '../api/axios'

function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (event) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const response = await api.post('auth/forgot-password/', { email: email.trim() })
      setMessage(response.data.message || 'If an account exists, a reset link has been sent.')
    } catch (requestError) {
      const data = requestError.response?.data
      setError(data?.email?.[0] || data?.detail || 'Unable to send the password reset email. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-12">
      <section className="w-full max-w-md rounded-3xl bg-white p-7 shadow-2xl sm:p-9">
        <Link to="/login" className="inline-flex items-center gap-2 text-sm font-semibold text-slate-500 hover:text-blue-600"><ArrowLeft size={16} /> Back to login</Link>
        <div className="mt-8 grid h-12 w-12 place-items-center rounded-2xl bg-blue-50 text-blue-700"><Mail size={22} /></div>
        <h1 className="mt-5 text-2xl font-extrabold text-slate-900">Forgot password?</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">Enter the email address associated with your WorkSphere account. If it exists, we will send you a password reset link.</p>
        {message && <div role="status" className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}
        {error && <div role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <label className="block text-sm font-semibold text-slate-700">Email address
            <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" required placeholder="you@example.com" className="mt-2 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-blue-500 focus:bg-white focus:ring-4 focus:ring-blue-500/10" />
          </label>
          <button type="submit" disabled={loading} className="w-full rounded-xl bg-blue-600 px-4 py-3 font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50">{loading ? 'Sending…' : 'Send reset link'}</button>
        </form>
        <p className="mt-6 flex items-center justify-center gap-2 text-xs text-slate-400"><ShieldCheck size={14} /> Your account security is important to us.</p>
      </section>
    </main>
  )
}

export default ForgotPassword

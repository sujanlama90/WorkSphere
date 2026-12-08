import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, LockKeyhole, ShieldCheck } from 'lucide-react'
import api from '../api/axios'

function ResetPassword() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [formData, setFormData] = useState({ new_password: '', confirm_new_password: '' })
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const uid = searchParams.get('uid')
  const token = searchParams.get('token')

  const fieldError = (field) => {
    const value = errors[field]
    return Array.isArray(value) ? value[0] : value
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setErrors({})
    setMessage('')
    if (!uid || !token) {
      setErrors({ general: 'This password reset link is incomplete. Please request a new link.' })
      return
    }
    setLoading(true)
    try {
      const response = await api.post('auth/reset-password/', {
        uid,
        token,
        ...formData,
      })
      setMessage(response.data.message || 'Password reset successfully.')
      window.setTimeout(() => navigate('/login', { replace: true }), 1800)
    } catch (requestError) {
      setErrors(requestError.response?.data || { general: 'Unable to reset password. Please request a new link.' })
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-12">
      <section className="w-full max-w-md rounded-3xl bg-white p-7 shadow-2xl sm:p-9">
        <Link to="/login" className="inline-flex items-center gap-2 text-sm font-semibold text-slate-500 hover:text-blue-600"><ArrowLeft size={16} /> Back to login</Link>
        <div className="mt-8 grid h-12 w-12 place-items-center rounded-2xl bg-blue-50 text-blue-700"><LockKeyhole size={22} /></div>
        <h1 className="mt-5 text-2xl font-extrabold text-slate-900">Set a new password</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">Choose a strong password for your WorkSphere account.</p>
        {message && <div role="status" className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}
        {fieldError('general') && <div role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{fieldError('general')}</div>}
        {fieldError('token') && <div role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{fieldError('token')}</div>}
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <label className="block text-sm font-semibold text-slate-700">New password
            <input type="password" autoComplete="new-password" value={formData.new_password} onChange={(event) => setFormData((current) => ({ ...current, new_password: event.target.value }))} required className="mt-2 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-blue-500 focus:bg-white focus:ring-4 focus:ring-blue-500/10" />
            {fieldError('new_password') && <span className="mt-1 block text-xs text-rose-600">{fieldError('new_password')}</span>}
          </label>
          <label className="block text-sm font-semibold text-slate-700">Confirm new password
            <input type="password" autoComplete="new-password" value={formData.confirm_new_password} onChange={(event) => setFormData((current) => ({ ...current, confirm_new_password: event.target.value }))} required className="mt-2 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-blue-500 focus:bg-white focus:ring-4 focus:ring-blue-500/10" />
            {fieldError('confirm_new_password') && <span className="mt-1 block text-xs text-rose-600">{fieldError('confirm_new_password')}</span>}
          </label>
          <button type="submit" disabled={loading || !!message} className="w-full rounded-xl bg-blue-600 px-4 py-3 font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50">{loading ? 'Resetting…' : 'Reset password'}</button>
        </form>
        <p className="mt-6 flex items-center justify-center gap-2 text-xs text-slate-400"><ShieldCheck size={14} /> Reset links are single-use and expire automatically.</p>
      </section>
    </main>
  )
}

export default ResetPassword

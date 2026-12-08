import { useState } from 'react'
import { LockKeyhole, Save, ShieldCheck } from 'lucide-react'
import api from '../api/axios'

function ChangePassword() {
  const [formData, setFormData] = useState({
    old_password: '',
    new_password: '',
    confirm_new_password: '',
  })
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)

  const getError = (field) => {
    const error = errors[field]
    return Array.isArray(error) ? error[0] : error
  }

  const handleChange = (event) => {
    setFormData((current) => ({ ...current, [event.target.name]: event.target.value }))
    setErrors({})
    setMessage('')
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setLoading(true)
    setErrors({})
    setMessage('')
    try {
      const response = await api.post('auth/change-password/', formData)
      setMessage(response.data.message || 'Your password has been changed.')
      setFormData({ old_password: '', new_password: '', confirm_new_password: '' })
    } catch (error) {
      setErrors(error.response?.data || { general: 'Unable to change your password.' })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <section>
        <div className="mb-2 inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-blue-700"><ShieldCheck size={13} /> Account security</div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-950">Change password</h2>
        <p className="mt-1 text-sm text-slate-500">Choose a strong password to keep your workspace account secure.</p>
      </section>

      {message && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{message}</div>}
      {getError('general') && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{getError('general')}</div>}

      <form onSubmit={handleSubmit} className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_2px_12px_rgba(15,23,42,.03)]">
        <div className="flex items-center gap-3 border-b border-slate-100 p-5 sm:p-7">
          <span className="grid h-11 w-11 place-items-center rounded-xl bg-blue-50 text-blue-700"><LockKeyhole size={20} /></span>
          <div><h3 className="text-sm font-bold text-slate-900">Password details</h3><p className="mt-1 text-xs text-slate-500">Your new password must meet the account security rules.</p></div>
        </div>
        <div className="space-y-5 p-5 sm:p-7">
          <label className="block text-xs font-semibold text-slate-600">Current password<input type="password" name="old_password" autoComplete="current-password" value={formData.old_password} onChange={handleChange} className="field-control mt-1.5" required />{getError('old_password') && <span className="mt-1 block text-xs text-rose-600">{getError('old_password')}</span>}</label>
          <label className="block text-xs font-semibold text-slate-600">New password<input type="password" name="new_password" autoComplete="new-password" value={formData.new_password} onChange={handleChange} className="field-control mt-1.5" required />{getError('new_password') && <span className="mt-1 block text-xs text-rose-600">{getError('new_password')}</span>}</label>
          <label className="block text-xs font-semibold text-slate-600">Confirm new password<input type="password" name="confirm_new_password" autoComplete="new-password" value={formData.confirm_new_password} onChange={handleChange} className="field-control mt-1.5" required />{getError('confirm_new_password') && <span className="mt-1 block text-xs text-rose-600">{getError('confirm_new_password')}</span>}</label>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-slate-50/70 px-5 py-4 sm:px-7">
          <p className="text-[11px] text-slate-400">Never share your password with anyone.</p>
          <button type="submit" disabled={loading} className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-xs font-bold text-white transition hover:bg-blue-700 disabled:opacity-50"><Save size={15} />{loading ? 'Updating…' : 'Update password'}</button>
        </div>
      </form>
    </div>
  )
}

export default ChangePassword

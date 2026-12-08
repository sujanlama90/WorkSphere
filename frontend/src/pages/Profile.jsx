import { useEffect, useState } from 'react'
import { Camera, Save, ShieldCheck, UserCircle } from 'lucide-react'
import api from '../api/axios'

function Profile() {
  const [profile, setProfile] = useState(null)
  const [profileFile, setProfileFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [errors, setErrors] = useState({})

  useEffect(() => {
    let active = true
    api.get('auth/profile/')
      .then((response) => { if (active) setProfile(response.data) })
      .catch((error) => { if (active) setErrors({ general: error.response?.data?.detail || 'Unable to load your profile.' }) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => () => {
    if (previewUrl.startsWith('blob:')) URL.revokeObjectURL(previewUrl)
  }, [previewUrl])

  const getError = (field) => {
    const value = errors[field]
    return Array.isArray(value) ? value[0] : value
  }

  const updateField = (event) => {
    setProfile((current) => ({ ...current, [event.target.name]: event.target.value }))
    setErrors({})
    setMessage('')
  }

  const choosePhoto = (event) => {
    const selected = event.target.files?.[0] || null
    if (!selected) return
    if (!selected.type.startsWith('image/')) {
      setErrors({ profile_picture: ['Please choose an image file.'] })
      return
    }
    setProfileFile(selected)
    setPreviewUrl(URL.createObjectURL(selected))
    setErrors({})
    setMessage('')
  }

  const saveProfile = async (event) => {
    event.preventDefault()
    setSaving(true)
    setErrors({})
    setMessage('')
    const fields = {
      first_name: profile.first_name || '',
      last_name: profile.last_name || '',
      email: profile.email || '',
      phone: profile.phone || '',
    }
    try {
      let payload = fields
      let config
      if (profileFile) {
        payload = new FormData()
        Object.entries(fields).forEach(([key, value]) => payload.append(key, value))
        payload.append('profile_picture', profileFile)
        config = { headers: { 'Content-Type': 'multipart/form-data' } }
      }
      const response = await api.patch('auth/profile/', payload, config)
      setProfile(response.data)
      setProfileFile(null)
      setPreviewUrl('')
      setMessage('Your profile has been updated.')
    } catch (error) {
      setErrors(error.response?.data || { general: 'Unable to update your profile.' })
    } finally {
      setSaving(false)
    }
  }

  if (loading) return <div className="mx-auto max-w-3xl"><div className="h-72 animate-pulse rounded-2xl bg-white" /></div>
  if (!profile) return <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{getError('general') || 'Profile unavailable.'}</div>

  const avatar = previewUrl || profile.profile_picture_url
  const name = [profile.first_name, profile.last_name].filter(Boolean).join(' ') || profile.username

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <section>
        <div className="mb-2 inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-blue-700"><UserCircle size={13} /> Account settings</div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-950">My profile</h2>
        <p className="mt-1 text-sm text-slate-500">Manage your personal information and profile photo.</p>
      </section>

      {message && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{message}</div>}
      {getError('general') && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{getError('general')}</div>}

      <form onSubmit={saveProfile} className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_2px_12px_rgba(15,23,42,.03)]">
        <div className="border-b border-slate-100 p-5 sm:p-7">
          <div className="flex flex-wrap items-center gap-5">
            {avatar ? <img src={avatar} alt="Profile" className="h-20 w-20 rounded-2xl object-cover ring-4 ring-slate-50" /> : <span className="grid h-20 w-20 place-items-center rounded-2xl bg-blue-100 text-2xl font-bold text-blue-700">{(profile.first_name || profile.username || 'U')[0].toUpperCase()}</span>}
            <div className="min-w-0 flex-1">
              <h3 className="text-sm font-bold text-slate-900">{name}</h3>
              <p className="mt-1 text-xs capitalize text-slate-500">{profile.role?.replaceAll('_', ' ').toLowerCase()} {profile.client_name ? `· ${profile.client_name}` : ''}</p>
              <label className="mt-3 inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 transition hover:bg-slate-50">
                <Camera size={15} /> Choose photo
                <input type="file" accept="image/*" className="sr-only" onChange={choosePhoto} />
              </label>
              {getError('profile_picture') && <p className="mt-2 text-xs text-rose-600">{getError('profile_picture')}</p>}
              <p className="mt-2 text-[10px] text-slate-400">Profile photos are stored securely with Cloudinary.</p>
            </div>
          </div>
        </div>

        <div className="grid gap-5 p-5 sm:grid-cols-2 sm:p-7">
          <label className="text-xs font-semibold text-slate-600">Username<input value={profile.username || ''} disabled className="field-control mt-1.5 bg-slate-50 text-slate-500" /></label>
          <label className="text-xs font-semibold text-slate-600">Role<input value={profile.role?.replaceAll('_', ' ') || ''} disabled className="field-control mt-1.5 bg-slate-50 text-slate-500" /></label>
          <label className="text-xs font-semibold text-slate-600">First name<input name="first_name" value={profile.first_name || ''} onChange={updateField} className="field-control mt-1.5" /></label>
          <label className="text-xs font-semibold text-slate-600">Last name<input name="last_name" value={profile.last_name || ''} onChange={updateField} className="field-control mt-1.5" /></label>
          <label className="text-xs font-semibold text-slate-600 sm:col-span-2">Email address<input type="email" name="email" value={profile.email || ''} onChange={updateField} className="field-control mt-1.5" />{getError('email') && <span className="mt-1 block text-xs text-rose-600">{getError('email')}</span>}</label>
          <label className="text-xs font-semibold text-slate-600">Phone number<input name="phone" value={profile.phone || ''} onChange={updateField} className="field-control mt-1.5" />{getError('phone') && <span className="mt-1 block text-xs text-rose-600">{getError('phone')}</span>}</label>
          <div className="flex items-end gap-2 rounded-xl bg-slate-50 p-3 text-[11px] leading-5 text-slate-500"><ShieldCheck size={16} className="shrink-0 text-emerald-600" />Your role and company access are managed by workspace administrators.</div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-slate-50/70 px-5 py-4 sm:px-7">
          <p className="text-[11px] text-slate-400">Changes apply to your WorkSphere account.</p>
          <button type="submit" disabled={saving} className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"><Save size={15} />{saving ? 'Saving…' : 'Save changes'}</button>
        </div>
      </form>
    </div>
  )
}

export default Profile

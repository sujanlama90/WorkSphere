import { useCallback, useEffect, useState } from 'react'
import { Download, FileArchive, FileText, Plus, RefreshCw, ShieldCheck, UploadCloud } from 'lucide-react'
import api from '../../api/axios'

const fetchAllPages = async (endpoint) => {
  const items = []
  let next = endpoint
  while (next) {
    const response = await api.get(next)
    if (Array.isArray(response.data)) {
      items.push(...response.data)
      break
    }
    items.push(...(response.data?.results || []))
    next = response.data?.next || null
  }
  return items
}
const date = (value) => value ? new Date(value).toLocaleString(undefined, { dateStyle: 'medium' }) : '—'
const errorText = (error) => error.response?.data?.detail || error.response?.data?.project?.[0] || error.response?.data?.file?.[0] || error.message || 'Request failed.'

function Deliverables() {
  const [user, setUser] = useState(null)
  const [projects, setProjects] = useState([])
  const [items, setItems] = useState([])
  const [payments, setPayments] = useState([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [downloading, setDownloading] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [form, setForm] = useState({ project: '', title: '', description: '' })
  const [file, setFile] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const profile = await api.get('auth/profile/')
      const currentUser = profile.data
      setUser(currentUser)
      if (!['ADMIN', 'PROJECT_MANAGER', 'CLIENT'].includes(currentUser.role)) {
        setError('Your account does not have permission to view project deliverables.')
        return
      }
      const [projectItems, deliverableItems, paymentItems] = await Promise.all([
        fetchAllPages('projects/'),
        fetchAllPages('projects/deliverables/'),
        fetchAllPages('payments/history/'),
      ])
      setProjects(projectItems)
      setItems(deliverableItems)
      setPayments(paymentItems)
    } catch (requestError) {
      setError(errorText(requestError))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { Promise.resolve().then(load) }, [load])

  const upload = async (event) => {
    event.preventDefault()
    if (!file) return
    setUploading(true)
    setError('')
    setNotice('')
    const payload = new FormData()
    payload.append('project', form.project)
    payload.append('title', form.title)
    payload.append('description', form.description)
    payload.append('file', file)
    try {
      await api.post('projects/deliverables/', payload, { headers: { 'Content-Type': 'multipart/form-data' } })
      setForm({ project: '', title: '', description: '' })
      setFile(null)
      setNotice('Deliverable uploaded successfully.')
      await load()
    } catch (requestError) {
      setError(errorText(requestError))
    } finally {
      setUploading(false)
    }
  }

  const download = async (item) => {
    setDownloading(item.id)
    setError('')
    try {
      const response = await api.get(`projects/deliverables/${item.id}/download/`, { responseType: 'blob' })
      const objectUrl = URL.createObjectURL(response.data)
      const anchor = document.createElement('a')
      anchor.href = objectUrl
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(objectUrl)
    } catch (requestError) {
      setError(errorText(requestError))
    } finally {
      setDownloading(null)
    }
  }

  if (loading) return <div className="h-64 animate-pulse rounded-2xl bg-white" />

  const canUpload = ['ADMIN', 'PROJECT_MANAGER'].includes(user?.role)
  const eligibleProjects = projects.filter((project) => {
    const paid = payments.filter((payment) => payment.project === project.id && payment.status === 'PAID').reduce((sum, payment) => sum + Number(payment.amount), 0)
    return project.status === 'COMPLETED' && Number(project.total_amount) > 0 && paid >= Number(project.total_amount)
  })

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-4"><div><div className="mb-2 inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-emerald-700"><FileArchive size={13} /> Secure project files</div><h2 className="text-2xl font-bold tracking-tight text-slate-950">Deliverables</h2><p className="mt-1 text-sm text-slate-500">Final project files are available to clients after project completion and full payment.</p></div><button onClick={load} className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"><RefreshCw size={15} /> Refresh</button></section>

      {error && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {notice && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{notice}</div>}

      {canUpload && <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6"><div className="mb-4 flex items-center gap-2"><UploadCloud size={18} className="text-blue-600" /><div><h3 className="text-sm font-bold text-slate-900">Upload a deliverable</h3><p className="mt-1 text-xs text-slate-500">Only completed, fully paid projects can receive final files.</p></div></div><form onSubmit={upload} className="grid gap-3 md:grid-cols-2"><label className="text-xs font-semibold text-slate-600">Project<select required value={form.project} onChange={(event) => setForm((value) => ({ ...value, project: event.target.value }))} className="field-control mt-1.5"><option value="">Select a project</option>{eligibleProjects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label><label className="text-xs font-semibold text-slate-600">Deliverable title<input required value={form.title} onChange={(event) => setForm((value) => ({ ...value, title: event.target.value }))} className="field-control mt-1.5" placeholder="e.g. Final source code" /></label><label className="text-xs font-semibold text-slate-600 md:col-span-2">Description<textarea rows={2} value={form.description} onChange={(event) => setForm((value) => ({ ...value, description: event.target.value }))} className="field-control mt-1.5" placeholder="Describe the file or delivery." /></label><label className="text-xs font-semibold text-slate-600 md:col-span-2">File<input required type="file" onChange={(event) => setFile(event.target.files?.[0] || null)} className="field-control mt-1.5 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-1.5 file:text-xs file:font-bold file:text-blue-700" /></label><div className="md:col-span-2"><button disabled={uploading || !file || !form.project || !form.title.trim()} className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"><Plus size={15} />{uploading ? 'Uploading…' : 'Upload deliverable'}</button></div>{eligibleProjects.length === 0 && <p className="md:col-span-2 text-xs text-slate-400">There are no completed, fully paid projects ready for deliverables.</p>}</form></section>}

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white"><div className="border-b border-slate-100 px-5 py-4"><h3 className="text-sm font-bold text-slate-900">Available files</h3><p className="mt-1 text-xs text-slate-500">{items.length} deliverable{items.length === 1 ? '' : 's'}</p></div>{items.length ? <div className="divide-y divide-slate-100">{items.map((item) => <article key={item.id} className="flex flex-wrap items-center gap-3 px-5 py-4 sm:px-6"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-700"><FileText size={18} /></span><div className="min-w-0 flex-1"><h4 className="truncate text-xs font-bold text-slate-900">{item.title}</h4><p className="mt-1 text-[10px] text-slate-500">{projects.find((project) => project.id === item.project)?.name || `Project #${item.project}`} · Uploaded {date(item.created_at)}</p>{item.description && <p className="mt-1 text-xs text-slate-500">{item.description}</p>}</div><button onClick={() => download(item)} disabled={downloading === item.id} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-slate-700 hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700 disabled:opacity-50"><Download size={15} />{downloading === item.id ? 'Preparing…' : 'Download'}</button></article>)}</div> : <div className="px-6 py-12 text-center"><FileArchive size={26} className="mx-auto text-slate-300" /><p className="mt-3 text-sm font-semibold text-slate-700">No deliverables available</p><p className="mt-1 text-xs text-slate-400">{user?.role === 'CLIENT' ? 'Final files will appear here after your project is completed and fully paid.' : 'Uploaded project deliverables will appear here.'}</p></div>}</section>

      <p className="flex items-start gap-2 text-[11px] leading-5 text-slate-400"><ShieldCheck size={14} className="mt-0.5 shrink-0" /> Files are downloaded through authenticated, private endpoints. They are not exposed through public media URLs.</p>
    </div>
  )
}

export default Deliverables

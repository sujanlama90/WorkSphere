import { useCallback, useEffect, useMemo, useState } from 'react'
import { CreditCard, RefreshCw, ShieldCheck, RotateCw } from 'lucide-react'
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
const money = (value) => new Intl.NumberFormat('en-NP', { style: 'currency', currency: 'NPR', maximumFractionDigits: 2 }).format(Number(value || 0))
const date = (value) => value ? new Date(value).toLocaleDateString(undefined, { dateStyle: 'medium' }) : '—'

function Status({ value }) {
  const style = value === 'PAID' ? 'bg-emerald-50 text-emerald-700 ring-emerald-100' : value === 'PENDING' ? 'bg-amber-50 text-amber-700 ring-amber-100' : 'bg-rose-50 text-rose-700 ring-rose-100'
  return <span className={`rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide ring-1 ring-inset ${style}`}>{value}</span>
}

function PaymentCenter() {
  const [user, setUser] = useState(null)
  const [projects, setProjects] = useState([])
  const [payments, setPayments] = useState([])
  const [loading, setLoading] = useState(true)
  const [paying, setPaying] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    setNotice('')
    try {
      const profileResponse = await api.get('auth/profile/')
      const profile = profileResponse.data
      setUser(profile)
      if (!['ADMIN', 'PROJECT_MANAGER', 'CLIENT'].includes(profile.role)) {
        setError('Your account does not have permission to view payment history.')
        return
      }
      const [projectItems, paymentItems] = await Promise.all([
        fetchAllPages('projects/'),
        fetchAllPages('payments/history/'),
      ])
      setProjects(projectItems)
      setPayments(paymentItems)
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.response?.data?.error || 'Unable to load payment information.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { Promise.resolve().then(load) }, [load])

  const summaries = useMemo(() => projects.map((project) => {
    const projectPayments = payments.filter((payment) => payment.project === project.id)
    const paid = projectPayments.filter((payment) => payment.status === 'PAID').reduce((total, payment) => total + Number(payment.amount), 0)
    const pending = projectPayments.some((payment) => payment.status === 'PENDING')
    const total = Number(project.total_amount || 0)
    return { ...project, paid, balance: Math.max(0, total - paid), pending, projectPayments }
  }), [projects, payments])

  const verifyPayment = async (paymentId) => {
    setPaying(`verify-${paymentId}`)
    setError('')
    setNotice('')
    try {
      const response = await api.post(`payments/${paymentId}/verify/`)
      await load()
      if (response.data?.message) setNotice(response.data.message)
    } catch (requestError) {
      const message = requestError.response?.data?.error || requestError.response?.data?.detail || 'Unable to check payment status. Please try again.'
      await load()
      setError(message)
    } finally {
      setPaying(null)
    }
  }

  const startMockPayment = async (project, paymentType) => {
    setPaying(`${project.id}-${paymentType}-MOCK`)
    setError('')
    setNotice('')
    try {
      const response = await api.post('payments/initiate/', {
        project: project.id,
        payment_type: paymentType,
        gateway: 'MOCK',
      })
      setNotice(`${response.data.message} ${response.data.note || ''}`)
      await load()
    } catch (requestError) {
      setError(requestError.response?.data?.error || requestError.response?.data?.detail || 'Unable to start mock payment.')
    } finally {
      setPaying(null)
    }
  }

  const verifyMockPayment = async (paymentId) => {
    setPaying(`mock-verify-${paymentId}`)
    setError('')
    setNotice('')
    try {
      const response = await api.post(`payments/mock/${paymentId}/verify/`)
      setNotice(response.data.message || 'Mock payment verified.')
      await load()
    } catch (requestError) {
      setError(requestError.response?.data?.error || requestError.response?.data?.detail || 'Unable to verify mock payment.')
    } finally {
      setPaying(null)
    }
  }

  const startPayment = async (project, paymentType) => {
    setPaying(`${project.id}-${paymentType}`)
    setError('')
    try {
      const response = await api.post('payments/initiate/', { project: project.id, payment_type: paymentType })
      const { payment_url: paymentUrl, payment_data: paymentData } = response.data
      if (!paymentUrl || !paymentData) throw new Error('The payment gateway response was incomplete.')
      const form = document.createElement('form')
      form.method = 'POST'
      form.action = paymentUrl
      Object.entries(paymentData).forEach(([key, value]) => {
        const input = document.createElement('input')
        input.type = 'hidden'
        input.name = key
        input.value = String(value)
        form.appendChild(input)
      })
      document.body.appendChild(form)
      form.submit()
    } catch (requestError) {
      setError(requestError.response?.data?.error || requestError.response?.data?.detail || requestError.message || 'Unable to start payment.')
      setPaying(null)
    }
  }

  if (loading) return <div className="space-y-4"><div className="h-28 animate-pulse rounded-2xl bg-white" /><div className="h-64 animate-pulse rounded-2xl bg-white" /></div>

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-4">
        <div><div className="mb-2 inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-blue-700"><CreditCard size={13} /> Billing & payments</div><h2 className="text-2xl font-bold tracking-tight text-slate-950">Payments</h2><p className="mt-1 text-sm text-slate-500">Review verified transactions and outstanding project balances.</p></div>
        <button onClick={load} className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"><RefreshCw size={15} /> Refresh</button>
      </section>

      {error && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {notice && <div role="status" className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">{notice}</div>}

      <section className="grid gap-4 sm:grid-cols-3">
        <article className="rounded-2xl border border-slate-200 bg-white p-5"><p className="text-xs font-semibold text-slate-500">Verified payments</p><p className="mt-2 text-2xl font-bold text-slate-950">{money(payments.filter((item) => item.status === 'PAID').reduce((sum, item) => sum + Number(item.amount), 0))}</p></article>
        <article className="rounded-2xl border border-slate-200 bg-white p-5"><p className="text-xs font-semibold text-slate-500">Pending transactions</p><p className="mt-2 text-2xl font-bold text-amber-600">{payments.filter((item) => item.status === 'PENDING').length}</p></article>
        <article className="rounded-2xl border border-slate-200 bg-white p-5"><p className="text-xs font-semibold text-slate-500">Projects with balance</p><p className="mt-2 text-2xl font-bold text-slate-950">{summaries.filter((item) => item.balance > 0).length}</p></article>
      </section>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
        <div className="border-b border-slate-100 px-5 py-4"><h3 className="text-sm font-bold text-slate-900">Project balances</h3><p className="mt-1 text-xs text-slate-500">Payment options are shown only to the client user assigned to each project.</p></div>
        {summaries.length ? <div className="divide-y divide-slate-100">{summaries.map((project) => <article key={project.id} className="space-y-3 px-5 py-5 sm:px-6">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><h4 className="text-sm font-bold text-slate-900">{project.name}</h4><p className="mt-1 text-xs text-slate-500">{project.client_name || 'Client'} · {project.status?.replaceAll('_', ' ')}</p></div><span className="text-sm font-bold text-slate-900">{money(project.total_amount)}</span></div>
          <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-emerald-500" style={{ width: `${project.total_amount > 0 ? Math.min(100, project.paid / Number(project.total_amount) * 100) : 0}%` }} /></div>
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs"><span className="text-slate-500">Paid <strong className="text-emerald-700">{money(project.paid)}</strong> <span className="mx-1 text-slate-300">·</span> Balance <strong className="text-slate-900">{money(project.balance)}</strong></span>
            {user?.role === 'CLIENT' && project.balance > 0 && <div className="flex flex-wrap gap-2">
              {project.pending ? <>
                <span className="rounded-lg bg-amber-50 px-3 py-2 font-semibold text-amber-700">Payment pending</span>
                {project.projectPayments.some((payment) => payment.status === 'PENDING' && payment.transaction_code === 'MOCK_PENDING') ? <span className="rounded-lg bg-violet-50 px-3 py-2 text-xs font-semibold text-violet-700">Waiting for Admin mock confirmation</span> : project.projectPayments.filter((payment) => payment.status === 'PENDING').map((payment) => (
                  <button key={payment.id} disabled={paying !== null} onClick={() => verifyPayment(payment.id)} className="inline-flex items-center gap-2 rounded-lg border border-blue-200 px-3 py-2 font-bold text-blue-700 hover:bg-blue-50 disabled:opacity-50">
                    <RotateCw size={13} className={paying === `verify-${payment.id}` ? 'animate-spin' : ''} />
                    {paying === `verify-${payment.id}` ? 'Checking…' : 'Check payment status'}
                  </button>
                ))}
              </> : project.paid === 0 ? <>
                <button disabled={paying !== null || Number(project.advance_percentage) <= 0 || Number(project.advance_percentage) >= 100} onClick={() => startPayment(project, 'ADVANCE')} className="rounded-lg border border-blue-200 px-3 py-2 font-bold text-blue-700 hover:bg-blue-50 disabled:opacity-50">{paying === `${project.id}-ADVANCE` ? 'Redirecting…' : `Pay ${project.advance_percentage}% advance`}</button>
                <button disabled={paying !== null} onClick={() => startPayment(project, 'FULL')} className="rounded-lg bg-blue-600 px-3 py-2 font-bold text-white hover:bg-blue-700 disabled:opacity-50">{paying === `${project.id}-FULL` ? 'Redirecting…' : 'Pay in full'}</button>
                <button disabled={paying !== null} onClick={() => startMockPayment(project, 'ADVANCE')} className="rounded-lg border border-violet-200 px-3 py-2 font-bold text-violet-700 hover:bg-violet-50 disabled:opacity-50">{paying === `${project.id}-ADVANCE-MOCK` ? 'Creating…' : 'Test advance (mock)'}</button>
                <button disabled={paying !== null} onClick={() => startMockPayment(project, 'FULL')} className="rounded-lg border border-violet-200 px-3 py-2 font-bold text-violet-700 hover:bg-violet-50 disabled:opacity-50">{paying === `${project.id}-FULL-MOCK` ? 'Creating…' : 'Test full (mock)'}</button>
              </> : project.status === 'COMPLETED' && <>
                <button disabled={paying !== null} onClick={() => startPayment(project, 'FINAL')} className="rounded-lg bg-blue-600 px-3 py-2 font-bold text-white hover:bg-blue-700 disabled:opacity-50">{paying === `${project.id}-FINAL` ? 'Redirecting…' : 'Pay final balance'}</button>
                <button disabled={paying !== null} onClick={() => startMockPayment(project, 'FINAL')} className="rounded-lg border border-violet-200 px-3 py-2 font-bold text-violet-700 hover:bg-violet-50 disabled:opacity-50">{paying === `${project.id}-FINAL-MOCK` ? 'Creating…' : 'Test final (mock)'}</button>
              </>}
            </div>}
          </div>
          {project.total_amount <= 0 && <p className="text-[11px] text-slate-400">A project amount has not been configured.</p>}
        </article>)}</div> : <div className="px-6 py-12 text-center"><CreditCard size={26} className="mx-auto text-slate-300" /><p className="mt-3 text-sm font-semibold text-slate-700">No projects available</p><p className="mt-1 text-xs text-slate-400">Projects linked to your account will appear here.</p></div>}
      </section>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
        <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-4"><ShieldCheck size={17} className="text-emerald-600" /><div><h3 className="text-sm font-bold text-slate-900">Transaction history</h3><p className="mt-1 text-xs text-slate-500">Only server-verified payments are marked as paid.</p></div></div>
        {payments.length ? <div className="divide-y divide-slate-100">{payments.map((payment) => <div key={payment.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 sm:px-6"><div><p className="text-xs font-bold text-slate-800">{payment.project_name || `Project #${payment.project}`} · {payment.payment_type}</p><p className="mt-1 text-[10px] text-slate-400">Transaction {payment.transaction_uuid} · {date(payment.paid_at || payment.created_at)}</p></div><div className="flex flex-wrap items-center gap-3"><strong className="text-sm text-slate-900">{money(payment.amount)}</strong><Status value={payment.status} />{user?.role === 'ADMIN' && payment.status === 'PENDING' && payment.transaction_code === 'MOCK_PENDING' && <button disabled={paying !== null} onClick={() => verifyMockPayment(payment.id)} className="rounded-lg bg-violet-600 px-3 py-2 text-xs font-bold text-white disabled:opacity-50">{paying === `mock-verify-${payment.id}` ? 'Confirming…' : 'Confirm mock payment'}</button>}</div></div>)}</div> : <p className="px-6 py-10 text-center text-xs text-slate-500">No payment transactions recorded yet.</p>}
      </section>
      <p className="flex items-start gap-2 text-[11px] leading-5 text-slate-400"><ShieldCheck size={14} className="mt-0.5 shrink-0" /> eSewa payments are verified by the WorkSphere server. Mock payments are test-only, transfer no real money, and require Admin confirmation.</p>
    </div>
  )
}

export default PaymentCenter

import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  Activity,
  BriefcaseBusiness,
  AlertCircle,
  Bell,
  CalendarDays,
  Check,
  CheckCircle2,
  Clock3,
  Download,
  FileText,
  FileArchive,
  FolderKanban,
  Plus,
  RefreshCw,
  Search,
  Send,
  Ticket,
  Users,
  X,
} from 'lucide-react'
import api from '../api/axios'

const workspaceSections = [
  { section: 'clients', icon: Users, roles: ['ADMIN', 'PROJECT_MANAGER'] },
  { section: 'join-requests', icon: Users, roles: ['ADMIN', 'CLIENT'] },
  { section: 'projects', icon: FolderKanban, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
  { section: 'archived-projects', icon: FileArchive, roles: ['ADMIN'] },
  { section: 'requests', icon: FileText, roles: ['ADMIN', 'CLIENT'] },
  { section: 'tasks', icon: CheckCircle2, roles: ['ADMIN', 'PROJECT_MANAGER'] },
  { section: 'tickets', icon: Ticket, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
  { section: 'notifications', icon: Bell, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
  { section: 'time', icon: Clock3, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE'] },
  { section: 'reports', icon: FileText, roles: ['ADMIN', 'PROJECT_MANAGER'] },
  { section: 'activity', icon: Activity, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
]

const statusOptions = {
  projects: ['PLANNING', 'IN_PROGRESS', 'ON_HOLD', 'COMPLETED', 'CANCELLED'],
  'join-requests': ['PENDING', 'APPROVED', 'REJECTED'],
  tasks: ['TODO', 'IN_PROGRESS', 'IN_REVIEW', 'COMPLETED'],
  tickets: ['OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED'],
  requests: ['PENDING', 'NEEDS_INFORMATION', 'APPROVED', 'REJECTED', 'CANCELLED'],
}

const priorityOptions = ['LOW', 'MEDIUM', 'HIGH', 'URGENT']

const sectionTitles = {
  clients: 'Client directory',
  'join-requests': 'Company access requests',
  projects: 'Projects',
  'archived-projects': 'Archived projects',
  requests: 'Project requests',
  tasks: 'Tasks',
  tickets: 'Support tickets',
  notifications: 'Notifications',
  time: 'Time tracking',
  reports: 'Reports',
  activity: 'Activity log',
}

const listData = (data) => {
  if (Array.isArray(data)) return data
  if (Array.isArray(data?.results)) return data.results
  return []
}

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

const displayStatus = (value) => (value || 'UNKNOWN').replaceAll('_', ' ')

const errorMessage = (error) => {
  const data = error.response?.data
  if (typeof data === 'string') return data
  if (data?.detail) return data.detail
  if (data?.error) return data.error
  if (data && typeof data === 'object') {
    const first = Object.values(data).flat()[0]
    if (typeof first === 'string') return first
  }
  return error.message || 'The request could not be completed.'
}

function Workspace() {
  const { section = 'projects' } = useParams()
  const navigate = useNavigate()
  const [user, setUser] = useState(null)
  const [data, setData] = useState([])
  const [projects, setProjects] = useState([])
  const [clients, setClients] = useState([])
  const [users, setUsers] = useState([])
  const [timeTasks, setTimeTasks] = useState([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState({})
  const [commentTicket, setCommentTicket] = useState(null)
  const [ticketComments, setTicketComments] = useState([])
  const [ticketAttachments, setTicketAttachments] = useState([])
  const [comment, setComment] = useState('')
  const [ticketFile, setTicketFile] = useState(null)
  const [activeTimer, setActiveTimer] = useState(null)
  const [reviewTarget, setReviewTarget] = useState(null)
  const [reviewStatus, setReviewStatus] = useState('')
  const [reviewFeedback, setReviewFeedback] = useState('')
  const [reviewManager, setReviewManager] = useState('')
  const [reviewAmount, setReviewAmount] = useState('')
  const [reviewAdvance, setReviewAdvance] = useState('30.00')
  const [resubmitTarget, setResubmitTarget] = useState(null)
  const [resubmitText, setResubmitText] = useState('')
  const [joinReviewTarget, setJoinReviewTarget] = useState(null)
  const [joinReviewStatus, setJoinReviewStatus] = useState('')
  const [joinReviewFeedback, setJoinReviewFeedback] = useState('')
  const [projectDetails, setProjectDetails] = useState(null)

  const loadSection = useCallback(async () => {
    if (!user) return
    setLoading(true)
    setError('')
    try {
      const endpoints = {
        clients: 'clients/clients/',
        'join-requests': 'clients/join-requests/',
        projects: 'projects/',
        'archived-projects': 'projects/archived/',
        requests: 'projects/requests/',
        tasks: 'tasks/',
        tickets: 'tickets/tickets/',
        notifications: 'notifications/',
        time: 'time-tracking/history/',
        activity: 'audit-logs/',
      }

      if (section === 'reports') {
        setData([])
        setLoading(false)
        return
      }

      // All DRF list endpoints are paginated. Load every page so workspace
      // lists, filters, selectors and counts do not silently stop at 10 rows.
      const items = await fetchAllPages(endpoints[section] || endpoints.projects)
      setData(items)
      if (section === 'projects') setProjects(items)
      if (section === 'archived-projects') setProjects(items)
      if (section === 'clients') setClients(items)
      if (section === 'time') {
        if (user.role === 'EMPLOYEE') {
          // Only employees execute tasks and start/stop their own timers.
          setActiveTimer(items.find((entry) => !entry.end_time && entry.user === user.id) || null)
          setTimeTasks(await fetchAllPages('tasks/'))
        } else {
          // PMs and Admins monitor team time; they do not run task timers.
          setActiveTimer(null)
          setTimeTasks([])
        }
      }

      if (section === 'join-requests' && user.role === 'CLIENT') {
        setClients(await fetchAllPages('clients/clients/'))
      }

      if (section === 'tasks' || section === 'tickets') {
        setProjects(await fetchAllPages('projects/'))
      }

      if (['ADMIN', 'PROJECT_MANAGER'].includes(user.role) && ['projects', 'archived-projects', 'tasks', 'tickets'].includes(section)) {
        setClients(await fetchAllPages('clients/clients/'))
      }

      if (['ADMIN', 'PROJECT_MANAGER'].includes(user.role) && ['projects', 'archived-projects', 'tasks', 'tickets', 'requests'].includes(section)) {
        try {
          setUsers(await fetchAllPages('auth/users/'))
        } catch {
          setUsers([])
        }
      }
    } catch (requestError) {
      setError(errorMessage(requestError))
    } finally {
      setLoading(false)
    }
  }, [section, user])

  useEffect(() => {
    let active = true
    api.get('auth/profile/')
      .then((response) => {
        if (active) setUser(response.data)
      })
      .catch(() => {
        if (active) navigate('/login', { replace: true })
      })
    return () => { active = false }
  }, [navigate])

  useEffect(() => {
    if (!user) return undefined
    let active = true
    Promise.resolve().then(() => {
      if (active) return loadSection()
      return undefined
    })
    return () => { active = false }
  }, [loadSection, user])

  // Keep notifications fresh while the page is open, and refresh when the
  // user returns to the tab. Background refreshes do not trigger the page loader.
  useEffect(() => {
    if (!user || section !== 'notifications') return undefined
    let active = true
    let inFlight = false

    const refreshNotifications = async () => {
      if (!active || inFlight || document.visibilityState === 'hidden') return
      inFlight = true
      try {
        const items = await fetchAllPages('notifications/')
        if (active) setData(items)
      } catch {
        // Keep the last successfully loaded notifications if a background
        // refresh temporarily fails.
      } finally {
        inFlight = false
      }
    }

    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') refreshNotifications()
    }

    window.addEventListener('focus', refreshNotifications)
    document.addEventListener('visibilitychange', handleVisibilityChange)
    const intervalId = window.setInterval(refreshNotifications, 20000)

    return () => {
      active = false
      window.removeEventListener('focus', refreshNotifications)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
      window.clearInterval(intervalId)
    }
  }, [section, user])

  const openForm = (item = null) => {
    setEditing(item)
    setNotice('')
    setError('')
    const defaults = {
      clients: { name: '', contact_person: '', email: '', phone: '', address: '', description: '', is_active: true },
      projects: {
        name: '', description: '', project_type: 'OTHER', client: '', client_user: '', project_manager: user?.role === 'PROJECT_MANAGER' ? user.id : '',
        start_date: '', deadline: '', status: 'PLANNING', priority: 'MEDIUM', total_amount: '0.00', advance_percentage: '30.00',
      },
      tasks: { project: '', title: '', description: '', assigned_to: '', due_date: '', status: 'TODO', priority: 'MEDIUM' },
      tickets: { project: '', title: '', description: '', assigned_to: '', status: 'OPEN', priority: 'MEDIUM' },
      requests: { name: '', description: '', requirements: '', project_type: 'OTHER', expected_start_date: '', expected_deadline: '' },
      'join-requests': { client: '' },
    }
    setForm(item ? { ...item } : defaults[section] || {})
    setFormOpen(true)
  }

  const saveForm = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const endpoint = {
        clients: 'clients/clients/',
        'join-requests': 'clients/join-requests/',
        projects: 'projects/',
        tasks: 'tasks/',
        tickets: 'tickets/tickets/',
        requests: 'projects/requests/',
      }[section]
      const payload = { ...form }
      if (section === 'join-requests' && payload.client) {
        payload.client = Number(payload.client)
      }
      if (section === 'projects' && user?.role === 'PROJECT_MANAGER') {
        payload.project_manager = user.id
      }
      if (section === 'tasks' && !payload.assigned_to) delete payload.assigned_to
      if (section === 'tickets' && !payload.assigned_to) delete payload.assigned_to
      if (section === 'projects' && !payload.employees) delete payload.employees
      if (['projects', 'tasks', 'tickets'].includes(section)) {
        if (section === 'projects' && Array.isArray(payload.employees)) {
        payload.employees = payload.employees.map(Number)
      }
      for (const field of ['client', 'client_user', 'project_manager', 'project', 'assigned_to']) {
          if (payload[field] !== undefined && payload[field] !== '') {
            payload[field] = Number(payload[field])
          }
        }
      }
      if (editing) {
        await api.patch(`${endpoint}${editing.id}/`, payload)
      } else {
        await api.post(endpoint, payload)
      }
      setFormOpen(false)
      setNotice(section === 'join-requests' ? 'Company access request submitted.' : editing ? 'Changes saved successfully.' : 'Created successfully.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    } finally {
      setSaving(false)
    }
  }

  const removeClient = async (item) => {
    if (!window.confirm(`Delete "${item.name}"?`)) return
    setError('')
    try {
      await api.delete(`clients/clients/${item.id}/`)
      setNotice('Client deleted.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const archiveProject = async (item) => {
    if (!window.confirm('Archive this project? It will be removed from active workspaces, but its payment and delivery history will be preserved.')) return
    setError('')
    try {
      await api.post(`projects/${item.id}/archive/`)
      setNotice('Project archived. Financial and delivery history has been preserved.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const restoreProject = async (item) => {
    if (!window.confirm(`Restore "${item.name}" to active projects?`)) return
    setError('')
    try {
      await api.post(`projects/${item.id}/restore/`)
      setNotice('Project restored successfully.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const deleteResource = async (item) => {
    const endpoints = {
      projects: 'projects/',
      tasks: 'tasks/',
      tickets: 'tickets/tickets/',
    }
    const confirmation = section === 'tasks'
      ? `Delete TODO task "${item.title}"? Its comments, attachments and activity records will also be removed. Tasks with time-tracking records cannot be deleted.`
      : `Delete "${item.name || item.title}"? This cannot be undone.`
    if (!window.confirm(confirmation)) return
    try {
      await api.delete(`${endpoints[section]}${item.id}/`)
      setNotice('Item deleted.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const updateStatus = async (item, value) => {
    const endpoint = section === 'tickets' ? 'tickets/tickets/' : 'tasks/'
    setError('')
    try {
      const response = await api.patch(`${endpoint}${item.id}/`, { status: value })
      setData((current) => current.map((entry) => entry.id === item.id ? response.data : entry))
      setNotice('Status updated.')
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const markRead = async (item) => {
    try {
      const response = await api.patch(`notifications/${item.id}/`, { is_read: true })
      setData((current) => current.map((entry) => entry.id === item.id ? response.data : entry))
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const openTicketComments = async (ticket) => {
    setCommentTicket(ticket)
    setComment('')
    try {
      const [commentResponse, attachmentResponse] = await Promise.all([
        api.get('tickets/comments/', { params: { ticket: ticket.id } }),
        api.get('tickets/attachments/', { params: { ticket: ticket.id } }),
      ])
      setTicketComments(listData(commentResponse.data))
      setTicketAttachments(listData(attachmentResponse.data))
    } catch (requestError) {
      setError(errorMessage(requestError))
      setTicketComments([])
      setTicketAttachments([])
    }
  }

  const postTicketComment = async (event) => {
    event.preventDefault()
    if (!comment.trim() || !commentTicket) return
    try {
      await api.post('tickets/comments/', { ticket: commentTicket.id, message: comment.trim() })
      setComment('')
      await openTicketComments(commentTicket)
      setNotice('Reply posted.')
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const uploadTicketFile = async (event) => {
    event.preventDefault()
    if (!ticketFile || !commentTicket) return
    const body = new FormData()
    body.append('ticket', commentTicket.id)
    body.append('file', ticketFile)
    try {
      await api.post('tickets/attachments/', body, { headers: { 'Content-Type': 'multipart/form-data' } })
      setTicketFile(null)
      setNotice('Attachment uploaded.')
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const downloadTicketAttachment = async (attachment) => {
    try {
      const response = await api.get(
        `tickets/attachments/${attachment.id}/download/`,
        { responseType: 'blob' },
      )
      const url = URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = attachment.file_name || `ticket-attachment-${attachment.id}`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const openReview = (item, decision) => {
    setReviewTarget(item)
    setReviewStatus(decision)
    setReviewFeedback('')
    setReviewManager('')
    setReviewAmount('')
    setReviewAdvance('30.00')
  }

  const reviewRequest = async (event) => {
    event.preventDefault()
    if (!reviewTarget) return
    if (reviewStatus !== 'APPROVED' && !reviewFeedback.trim()) {
      setError('Add feedback when requesting information or rejecting a request.')
      return
    }
    try {
      const payload = { status: reviewStatus, admin_feedback: reviewFeedback.trim() }
      if (reviewStatus === 'APPROVED') {
        payload.project_manager = Number(reviewManager)
        payload.total_amount = reviewAmount
        payload.advance_percentage = reviewAdvance
      }
      await api.post(`projects/requests/${reviewTarget.id}/review/`, payload)
      setReviewTarget(null)
      setNotice('Request reviewed.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const resubmitRequest = async (event) => {
    event.preventDefault()
    if (!resubmitTarget || !resubmitText.trim()) return
    try {
      await api.post(`projects/requests/${resubmitTarget.id}/resubmit/`, { additional_information: resubmitText.trim() })
      setResubmitTarget(null)
      setResubmitText('')
      setNotice('Additional information submitted.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const cancelProjectRequest = async (item) => {
    const confirmed = window.confirm(
      `Cancel project request "${item.name}"? This action cannot be undone.`
    )
    if (!confirmed) return
    setError('')
    try {
      await api.post(`projects/requests/${item.id}/cancel/`)
      setNotice('Project request cancelled successfully.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const openJoinReview = (item, status) => {
    setJoinReviewTarget(item)
    setJoinReviewStatus(status)
    setJoinReviewFeedback('')
  }

  const reviewJoinRequest = async (event) => {
    event.preventDefault()
    if (!joinReviewTarget) return
    try {
      await api.post(`clients/join-requests/${joinReviewTarget.id}/review/`, {
        status: joinReviewStatus,
        admin_feedback: joinReviewFeedback.trim(),
      })
      setJoinReviewTarget(null)
      setNotice(`Company access request ${joinReviewStatus.toLowerCase()}.`)
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const startTimer = async (event) => {
    event.preventDefault()
    try {
      const response = await api.post('time-tracking/start/', {
        task: Number(form.task),
        description: form.description || '',
      })
      setActiveTimer(response.data)
      setNotice('Timer started.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const stopTimer = async () => {
    if (!activeTimer) return
    try {
      await api.post('time-tracking/stop/', { time_entry: activeTimer.id })
      setActiveTimer(null)
      setNotice('Timer stopped and entry saved.')
      await loadSection()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const downloadReport = async (report) => {
    try {
      const reportEndpoints = {
        projects: 'projects/',
        tasks: 'tasks/',
        'employees/performance': 'employees/performance/',
        payments: 'payments/',
      }
      const reportFilenames = {
        projects: 'projects_report.csv',
        tasks: 'tasks_report.csv',
        'employees/performance': 'employee_performance_report.csv',
        payments: 'payment_report.csv',
      }
      const endpoint = reportEndpoints[report]
      if (!endpoint) throw new Error('This report is not available.')
      const response = await api.get(`reports/${endpoint}`, { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = reportFilenames[report]
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  const filteredData = useMemo(() => data.filter((item) => {
    const searchable = [
      item.name, item.title, item.description, item.client_name, item.username,
      item.company_name, item.requested_by_name, item.project_type,
      item.message, item.action, item.model_name, item.notification_type,
    ].filter(Boolean).join(' ').toLowerCase()
    const matchesQuery = searchable.includes(query.toLowerCase())
    const matchesFilter = filter === 'ALL' ||
      item.status === filter ||
      (filter === 'UNREAD' && !item.is_read)
    return matchesQuery && matchesFilter
  }), [data, filter, query])

  if (!user) {
    return <LoadingState label="Loading your workspace..." />
  }

  const activeSection = workspaceSections.find((item) => item.section === section && item.roles.includes(user.role))
  if (!activeSection) {
    return <div className="p-8"><p>This section is not available for your account.</p><Link className="text-blue-700" to="/dashboard">Return to dashboard</Link></div>
  }
  const PageIcon = activeSection?.icon || FileText
  const hasPendingJoinRequest = section === 'join-requests' && data.some((item) => item.status === 'PENDING')
  const hasApprovedJoinRequest = section === 'join-requests' && data.some((item) => item.status === 'APPROVED')
  const canCreate = (
    section === 'clients' && ['ADMIN', 'PROJECT_MANAGER'].includes(user.role)
  ) || (
    section === 'projects' && user.role === 'ADMIN'
  ) || (
    section === 'tasks' && ['ADMIN', 'PROJECT_MANAGER'].includes(user.role)
  ) || (
    section === 'tickets' && ['ADMIN', 'PROJECT_MANAGER', 'CLIENT'].includes(user.role)
  ) || (
    section === 'requests' && user.role === 'CLIENT'
  ) || (
    section === 'join-requests' && user.role === 'CLIENT' && !hasPendingJoinRequest && !hasApprovedJoinRequest
  )

  return (
    <div className="space-y-6">
      <div className="mx-auto max-w-[1440px] space-y-6">

          <section className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <div className="mb-2 inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-blue-700"><PageIcon size={14} />{displayStatus(user.role)}</div>
              <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">{sectionTitles[section] || 'Reports'}</h2>
              <p className="mt-1 text-sm text-slate-500">{getSectionDescription(section, user.role)}</p>
            </div>
            {['clients', 'join-requests', 'projects', 'archived-projects', 'requests', 'tasks', 'tickets', 'notifications', 'activity'].includes(section) && (
              <div className="flex flex-wrap gap-2">
                <button onClick={loadSection} disabled={loading} className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50"><RefreshCw size={15} className={loading ? 'animate-spin' : ''} /> Refresh</button>
                {canCreate && <button onClick={() => openForm()} className="inline-flex h-10 items-center gap-2 rounded-xl bg-blue-600 px-3.5 text-xs font-semibold text-white shadow-sm hover:bg-blue-700"><Plus size={15} />{section === 'requests' ? 'New request' : section === 'join-requests' ? 'Request to join' : `New ${section === 'clients' ? 'client' : section === 'projects' ? 'project' : section === 'tasks' ? 'task' : 'ticket'}`}</button>}
                <label className="relative">
                  <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search..." className="h-10 w-52 rounded-xl border border-slate-200 bg-white pl-9 pr-3 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-500/10" />
                </label>
                {statusOptions[section] ? <select value={filter} onChange={(event) => setFilter(event.target.value)} className="h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm outline-none focus:border-blue-500"><option value="ALL">All statuses</option>{statusOptions[section].map((status) => <option key={status} value={status}>{displayStatus(status)}</option>)}</select> : section === 'notifications' ? <select value={filter} onChange={(event) => setFilter(event.target.value)} className="h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm"><option value="ALL">All notifications</option><option value="UNREAD">Unread only</option></select> : null}
              </div>
            )}
          </section>

          {notice && <div role="status" className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"><CheckCircle2 size={17} />{notice}<button className="ml-auto" onClick={() => setNotice('')} aria-label="Dismiss"><X size={16} /></button></div>}
          {error && <div role="alert" className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"><AlertCircle size={17} className="mt-0.5 shrink-0" /><span>{error}</span><button className="ml-auto" onClick={() => setError('')} aria-label="Dismiss"><X size={16} /></button></div>}

          {loading ? <LoadingState label={`Loading ${sectionTitles[section]?.toLowerCase() || 'workspace'}...`} /> : (
            <>
              {section === 'clients' && <ClientsView items={filteredData} onEdit={openForm} onDelete={removeClient} canManage={['ADMIN', 'PROJECT_MANAGER'].includes(user.role)} canDelete={user.role === 'ADMIN'} />}
              {section === 'join-requests' && <JoinRequestsView items={filteredData} role={user.role} onReview={openJoinReview} />}
              {section === 'projects' && <ProjectsView items={filteredData} clients={clients} users={users} user={user} onViewDetails={setProjectDetails} onEdit={openForm} onDelete={deleteResource} onArchive={archiveProject} canManage={['ADMIN', 'PROJECT_MANAGER'].includes(user.role)} canDelete={user.role === 'ADMIN'} />}
              {section === 'archived-projects' && <ArchivedProjectsView items={filteredData} onRestore={restoreProject} onViewDetails={setProjectDetails} />}
              {section === 'requests' && <RequestsView items={filteredData} role={user.role} onReview={openReview} onResubmit={(item) => { setResubmitTarget(item); setResubmitText('') }} onCancel={cancelProjectRequest} />}
              {section === 'tasks' && <TasksView items={filteredData} projects={projects} user={user} onEdit={openForm} onDelete={deleteResource} onStatus={updateStatus} />}
              {section === 'tickets' && <TicketsView items={filteredData} projects={projects} role={user.role} onEdit={openForm} onDelete={deleteResource} onStatus={updateStatus} onComments={openTicketComments} />}
              {section === 'notifications' && <NotificationsView items={filteredData} onRead={markRead} />}
              {section === 'time' && <TimeView items={data} tasks={timeTasks} activeTimer={activeTimer} role={user.role} form={form} setForm={setForm} onStart={startTimer} onStop={stopTimer} />}
              {section === 'reports' && <ReportsView onDownload={downloadReport} />}
              {section === 'activity' && <ActivityView items={filteredData} />}
            </>
          )}
      </div>

      {formOpen && <Modal title={`${editing ? 'Edit' : 'Create'} ${sectionTitles[section]?.replace(/s$/, '') || 'item'}`} onClose={() => setFormOpen(false)}>
        <form onSubmit={saveForm} className="space-y-4">
          <ResourceFields section={section} form={form} setForm={setForm} projects={projects} clients={clients} users={users} role={user.role} editing={Boolean(editing)} />
          {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button type="button" onClick={() => setFormOpen(false)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600">Cancel</button>
            <button disabled={saving} className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{saving && <RefreshCw size={15} className="animate-spin" />}{editing ? 'Save changes' : 'Create'}</button>
          </div>
        </form>
      </Modal>}

      {projectDetails && <Modal title={projectDetails.name} subtitle={`Project #${projectDetails.id} · ${displayStatus(projectDetails.status)}`} onClose={() => setProjectDetails(null)}>
        <div className="space-y-5">
          <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Description</p><p className="mt-1 whitespace-pre-wrap text-sm leading-6 text-slate-700">{projectDetails.description || 'No project description provided.'}</p></div>
          <div className="grid gap-4 sm:grid-cols-2">
            <DetailField label="Client company" value={projectDetails.client_name || clients.find((client) => client.id === projectDetails.client)?.name} />
            <DetailField label="Client contact" value={projectDetails.client_user_name} />
            <DetailField label="Project manager" value={projectDetails.project_manager_name} />
            <DetailField label="Project type" value={displayStatus(projectDetails.project_type)} />
            <DetailField label="Status" value={displayStatus(projectDetails.status)} />
            <DetailField label="Priority" value={displayStatus(projectDetails.priority)} />
            <DetailField label="Start date" value={projectDetails.start_date} />
            <DetailField label="Deadline" value={projectDetails.deadline} />
            <DetailField label="Total amount" value={projectDetails.total_amount ? `NPR ${projectDetails.total_amount}` : 'Not set'} />
            <DetailField label="Advance percentage" value={projectDetails.advance_percentage ? `${projectDetails.advance_percentage}%` : 'Not set'} />
            <DetailField label="Payment records" value={projectDetails.has_payment_records ? 'Preserved in Payment Center' : 'None'} />
            <DetailField label="Deliverables" value={projectDetails.has_deliverables ? 'Preserved' : 'None'} />
            {projectDetails.is_archived && <DetailField label="Archived at" value={formatDate(projectDetails.archived_at)} />}
          </div>
          <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Assigned employees</p><div className="mt-2 flex flex-wrap gap-2">{(projectDetails.employees || []).length ? projectDetails.employees.map((employeeId) => { const employee = users.find((entry) => entry.id === employeeId); return <span key={employeeId} className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700">{employee ? ([employee.first_name, employee.last_name].filter(Boolean).join(' ') || employee.username) : `Employee #${employeeId}`}</span> }) : <p className="text-sm text-slate-500">No employees assigned yet.</p>}</div></div>
          {(projectDetails.has_payment_records || projectDetails.has_deliverables) && <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-4 text-sm font-semibold">
            {projectDetails.has_payment_records && <Link to="/workspace/payments" className="text-blue-700 hover:underline">View payment history</Link>}
            {projectDetails.has_deliverables && <Link to="/workspace/deliverables" className="text-blue-700 hover:underline">View deliverables</Link>}
          </div>}
          <div className="text-xs text-slate-400">Created: {formatDate(projectDetails.created_at)} · Last updated: {formatDate(projectDetails.updated_at)}</div>
        </div>
      </Modal>}

      {commentTicket && <Modal title={commentTicket.title} subtitle={`Ticket #${commentTicket.id} · ${displayStatus(commentTicket.status)}`} onClose={() => setCommentTicket(null)}>
        {ticketAttachments.length > 0 && <div className="mb-4 space-y-2 border-b border-slate-100 pb-4">{ticketAttachments.map((attachment) => <button type="button" key={attachment.id} onClick={() => downloadTicketAttachment(attachment)} className="flex items-center gap-2 text-sm text-blue-700 hover:underline"><FileText size={15} />{attachment.file_name || `Attachment #${attachment.id}`}</button>)}</div>}
        <div className="max-h-[50vh] space-y-3 overflow-y-auto">
          {ticketComments.length ? ticketComments.map((entry) => <article key={entry.id} className="rounded-xl bg-slate-50 p-3"><div className="flex items-center justify-between gap-3 text-xs text-slate-500"><div className="flex items-center gap-2">{entry.user_profile_picture_url ? <img src={entry.user_profile_picture_url} alt="" className="h-8 w-8 rounded-full object-cover" /> : <span className="grid h-8 w-8 place-items-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">{entry.user?.charAt(0)?.toUpperCase() || 'U'}</span>}<strong>{entry.user || 'Workspace member'}</strong></div><span>{formatDate(entry.created_at)}</span></div><p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{entry.message}</p></article>) : <p className="py-6 text-center text-sm text-slate-500">No replies yet.</p>}
        </div>
        <form onSubmit={postTicketComment} className="mt-4 flex gap-2"><input value={comment} onChange={(event) => setComment(event.target.value)} placeholder="Write a reply..." className="min-w-0 flex-1 rounded-xl border border-slate-200 px-3 py-2.5 text-sm" required /><button className="rounded-xl bg-blue-600 px-4 text-white" aria-label="Send reply"><Send size={17} /></button></form>
        <form onSubmit={uploadTicketFile} className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4"><input type="file" onChange={(event) => setTicketFile(event.target.files?.[0] || null)} className="min-w-0 flex-1 text-xs" /><button disabled={!ticketFile} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold disabled:opacity-40">Upload attachment</button></form>
      </Modal>}

      {reviewTarget && <Modal title="Review project request" subtitle={reviewTarget.name} onClose={() => setReviewTarget(null)}>
        <form onSubmit={reviewRequest} className="space-y-4">
          {reviewStatus === 'APPROVED' ? <>
            <label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Project manager *</span><select required value={reviewManager} onChange={(event) => setReviewManager(event.target.value)} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"><option value="">Select a manager</option>{users.filter((item) => item.role === 'PROJECT_MANAGER' && item.is_active).map((item) => <option key={item.id} value={item.id}>{item.first_name ? `${item.first_name} ${item.last_name}` : item.username}</option>)}</select></label>
            <label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Project amount (NPR) *</span><input required type="number" min="0.01" step="0.01" value={reviewAmount} onChange={(event) => setReviewAmount(event.target.value)} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" placeholder="Enter agreed project amount" /></label>
            <label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Advance payment (%) *</span><input required type="number" min="0.01" max="99.99" step="0.01" value={reviewAdvance} onChange={(event) => setReviewAdvance(event.target.value)} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" /></label>
          </> : <label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Feedback for the client *</span><textarea required rows={4} value={reviewFeedback} onChange={(event) => setReviewFeedback(event.target.value)} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" placeholder="Explain what is needed or why the request was declined." /></label>}
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setReviewTarget(null)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600">Cancel</button><button className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white">{reviewStatus === 'APPROVED' ? 'Approve request' : reviewStatus === 'REJECTED' ? 'Reject request' : 'Request information'}</button></div>
        </form>
      </Modal>}

      {joinReviewTarget && <Modal title="Review company access request" subtitle={`Request #${joinReviewTarget.id} · ${joinReviewTarget.company_name || `Company #${joinReviewTarget.client}`}`} onClose={() => setJoinReviewTarget(null)}>
        <form onSubmit={reviewJoinRequest} className="space-y-4">
          <label className="block">
            <span className="mb-1.5 block text-xs font-semibold text-slate-600">Feedback (optional)</span>
            <textarea rows={4} value={joinReviewFeedback} onChange={(event) => setJoinReviewFeedback(event.target.value)} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" placeholder="Add a note for the client user." />
          </label>
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button type="button" onClick={() => setJoinReviewTarget(null)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600">Cancel</button>
            <button className={`rounded-xl px-4 py-2.5 text-sm font-semibold text-white ${joinReviewStatus === 'APPROVED' ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-red-600 hover:bg-red-700'}`}>{joinReviewStatus === 'APPROVED' ? 'Approve request' : 'Reject request'}</button>
          </div>
        </form>
      </Modal>}

      {resubmitTarget && <Modal title="Provide additional information" subtitle={resubmitTarget.name} onClose={() => setResubmitTarget(null)}>
        <form onSubmit={resubmitRequest} className="space-y-4"><label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Additional information *</span><textarea required rows={5} value={resubmitText} onChange={(event) => setResubmitText(event.target.value)} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" placeholder="Add the details requested by the review team." /></label><div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setResubmitTarget(null)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600">Cancel</button><button className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white">Resubmit</button></div></form>
      </Modal>}
    </div>
  )
}

function getSectionDescription(section, role) {
  const descriptions = {
    clients: 'Keep client organizations and contact details organized.',
    'join-requests': role === 'ADMIN' ? 'Review requests from client users to join a company.' : 'Request access to your company workspace and follow the review status.',
    projects: 'Track project ownership, delivery dates and progress.',
    'archived-projects': 'Review archived projects and restore them when work needs to resume.',
    requests: role === 'ADMIN' ? 'Review incoming client project requests.' : 'Submit a project brief and follow its review status.',
    tasks: 'Plan work, manage priorities and keep delivery moving.',
    tickets: 'Coordinate client support requests and their resolution.',
    notifications: 'Stay up to date with important workspace activity.',
    time: 'Start and stop a timer for a task, then review recorded hours.',
    reports: 'Export project, task, employee performance and payment data as CSV reports.',
    activity: 'Review recent changes and actions in your workspace.',
  }
  return descriptions[section] || 'Manage your work in WorkSphere.'
}

function ClientsView({ items, onEdit, onDelete, canManage, canDelete }) {
  return <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{items.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div className="flex items-start justify-between gap-3"><div className="flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-xl bg-blue-50 text-blue-700"><Users size={20} /></span><div><h3 className="font-bold">{item.name}</h3><p className="text-xs text-slate-500">{item.contact_person || 'Client organization'}</p></div></div><StatusPill value={item.is_active ? 'ACTIVE' : 'INACTIVE'} /></div>
    <div className="mt-5 space-y-2 text-sm text-slate-600"><p>{item.email || 'No email provided'}</p><p>{item.phone || 'No phone provided'}</p><p className="line-clamp-2 text-xs text-slate-500">{item.address || item.description || 'No additional details.'}</p></div>
    {canManage && <div className="mt-5 flex gap-2 border-t border-slate-100 pt-4"><button onClick={() => onEdit(item)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold hover:bg-slate-50">Edit</button>{canDelete && <button onClick={() => onDelete(item)} className="rounded-lg border border-red-100 px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50">Delete</button>}</div>}
  </article>)}<EmptyState show={!items.length} title="No clients found" body="Create a client to start organizing projects by organization." /></div>
}

function ProjectsView({ items, clients, users, user, onViewDetails, onEdit, onDelete, onArchive, canManage, canDelete }) {
  return <div className="grid gap-4 xl:grid-cols-2">{items.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div className="flex items-start justify-between gap-3"><div className="flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-xl bg-violet-50 text-violet-700"><FolderKanban size={20} /></span><div><h3 className="font-bold">{item.name}</h3><p className="text-xs text-slate-500">{item.client_name || clients.find((client) => client.id === item.client)?.name || `Client #${item.client}`}{item.project_type && ` · ${displayStatus(item.project_type)}`}</p></div></div><StatusPill value={item.status} /></div>
    <p className="mt-4 line-clamp-2 text-sm leading-6 text-slate-600">{item.description || 'No project description provided.'}</p>
    <div className="mt-5 grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-4 text-xs"><div><span className="text-slate-400">Project manager</span><strong className="mt-1 block text-slate-700">{item.project_manager_name || 'Assigned manager'}</strong></div><div><span className="text-slate-400">Client contact</span><strong className="mt-1 block text-slate-700">{item.client_user_name || 'Not specified'}</strong></div><div><span className="text-slate-400">Priority</span><strong className="mt-1 block text-slate-700">{displayStatus(item.priority)}</strong></div><div><span className="text-slate-400">Start date</span><strong className="mt-1 block text-slate-700">{item.start_date || '—'}</strong></div><div><span className="text-slate-400">Deadline</span><strong className="mt-1 block text-slate-700">{item.deadline || '—'}</strong></div></div>
    <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4">{user.role === 'ADMIN' && <button onClick={() => onViewDetails(item)} className="rounded-lg bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-100">View details</button>}{canManage && <button onClick={() => onEdit(item)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold hover:bg-slate-50">Edit project</button>}{canDelete && ((item.has_payment_records || item.has_deliverables) ? <button onClick={() => onArchive(item)} className="rounded-lg border border-amber-200 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-50">Archive project</button> : <button onClick={() => onDelete(item)} className="rounded-lg border border-red-100 px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50">Delete project</button>)}</div>
    {user.role === 'CLIENT' && <p className="mt-4 text-xs text-slate-400">Project #{item.id}</p>}
  </article>)}<EmptyState show={!items.length} title="No projects yet" body="Projects available to your account will appear here." /></div>
}

function ArchivedProjectsView({ items, onRestore, onViewDetails }) {
  return <div className="space-y-4">
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Archived projects are hidden from active workspaces. Payment records, tasks, comments, attachments and time history remain stored.</div>
    <div className="grid gap-4 xl:grid-cols-2">{items.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-wide text-amber-700">Archived project #{item.id}</p><h3 className="mt-1 font-bold">{item.name}</h3><p className="mt-1 text-xs text-slate-500">{item.client_name || `Client #${item.client}`} · {item.project_manager_name || 'No manager'}</p></div><StatusPill value="ARCHIVED" /></div>
      <p className="mt-3 line-clamp-2 text-sm text-slate-600">{item.description || 'No project description provided.'}</p>
      <p className="mt-3 text-xs text-slate-400">Archived {formatDate(item.archived_at)} · Financial and delivery history preserved</p>
      <div className="mt-4 flex gap-2 border-t border-slate-100 pt-4"><button onClick={() => onViewDetails(item)} className="rounded-lg bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700">View details</button><button onClick={() => onRestore(item)} className="rounded-lg border border-emerald-200 px-3 py-2 text-xs font-semibold text-emerald-700 hover:bg-emerald-50">Restore project</button></div>
    </article>)}<EmptyState show={!items.length} title="No archived projects" body="Projects archived by an Admin will appear here." /></div>
  </div>
}

function JoinRequestsView({ items, role, onReview }) {
  const pendingRequest = items.some((item) => item.status === 'PENDING')
  const approvedRequest = items.some((item) => item.status === 'APPROVED')
  return <div className="space-y-4">
    {role === 'ADMIN' && <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900">
      The requesting user's identity is not included here. Verify the requester independently before approving company access.
    </div>}
    {role === 'CLIENT' && (pendingRequest || approvedRequest) && <div className={`rounded-2xl border p-4 text-sm ${approvedRequest ? 'border-emerald-200 bg-emerald-50 text-emerald-800' : 'border-blue-200 bg-blue-50 text-blue-800'}`}>
      {approvedRequest ? 'Your company access request was approved. You can now use your company workspace.' : 'Your company access request is awaiting administrator review.'}
    </div>}
    {items.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><p className="text-xs font-semibold uppercase tracking-wide text-blue-600">Request #{item.id}</p><h3 className="mt-1 text-lg font-bold">{item.company_name || `Company #${item.client}`}</h3></div>
        <StatusPill value={item.status} />
      </div>
      <p className="mt-2 text-xs text-slate-500">Submitted {formatDate(item.created_at)}</p>
      {item.admin_feedback && <p className="mt-4 rounded-xl border border-amber-100 bg-amber-50 p-3 text-sm text-amber-800"><strong>Administrator feedback:</strong> {item.admin_feedback}</p>}
      {role === 'ADMIN' && item.status === 'PENDING' && <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
        <button onClick={() => onReview(item, 'APPROVED')} className="rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white">Approve access</button>
        <button onClick={() => onReview(item, 'REJECTED')} className="rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-700">Reject</button>
      </div>}
    </article>)}
    <EmptyState show={!items.length} title="No company access requests" body={role === 'CLIENT' ? 'Submit a request to join your company workspace.' : 'Client users have not requested company access yet.'} />
  </div>
}

function RequestsView({ items, role, onReview, onResubmit, onCancel }) {
  return <div className="space-y-4">{items.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-wide text-blue-600">Request #{item.id} · {item.client_name || 'Your organization'}{item.requested_by_name && ` · Submitted by ${item.requested_by_name}`}</p><h3 className="mt-1 text-lg font-bold">{item.name}</h3><p className="mt-1 text-xs text-slate-500">{displayStatus(item.project_type || 'OTHER')}</p></div><StatusPill value={item.status} /></div><p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-600">{item.description}</p>{item.requirements && <p className="mt-3 rounded-xl bg-slate-50 p-3 text-sm text-slate-600"><strong>Requirements:</strong> {item.requirements}</p>}<div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-xs text-slate-500"><span>Expected start: {item.expected_start_date}</span><span>Expected deadline: {item.expected_deadline}</span></div>{item.admin_feedback && <p className="mt-4 rounded-xl border border-amber-100 bg-amber-50 p-3 text-sm text-amber-800"><strong>Feedback:</strong> {item.admin_feedback}</p>}{role === 'ADMIN' && ['PENDING', 'NEEDS_INFORMATION'].includes(item.status) && <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4"><button onClick={() => onReview(item, 'APPROVED')} className="rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white">Approve & create project</button><button onClick={() => onReview(item, 'NEEDS_INFORMATION')} className="rounded-lg border border-amber-200 px-3 py-2 text-xs font-semibold text-amber-800">Request more information</button><button onClick={() => onReview(item, 'REJECTED')} className="rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-700">Reject</button></div>}{role === 'CLIENT' && item.status === 'NEEDS_INFORMATION' && <button onClick={() => onResubmit(item)} className="mt-4 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white">Resubmit information</button>}{role === 'CLIENT' && ['PENDING', 'NEEDS_INFORMATION'].includes(item.status) && <div className="mt-4 border-t border-slate-100 pt-4"><button onClick={() => onCancel(item)} className="rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50">Cancel request</button></div>}</article>)}<EmptyState show={!items.length} title="No project requests" body={role === 'CLIENT' ? 'Submit a request to begin discussing a new project. If your account is not linked to a company yet, request company access first.' : 'There are no requests waiting for review.'} /></div>
}

function TasksView({ items, projects, user, onEdit, onDelete, onStatus }) {
  const mayManage = ['ADMIN', 'PROJECT_MANAGER'].includes(user.role)
  return <div className="space-y-3">{items.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:flex sm:items-center sm:gap-4">
    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><CheckCircle2 size={20} /></span>
    <div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><Link to={`/tasks/${item.id}`} className="font-bold hover:text-blue-700">{item.title}</Link><StatusPill value={item.status} /><StatusPill value={item.priority} /></div><p className="mt-1 line-clamp-1 text-xs text-slate-500">{item.description || 'No description'} · {projects.find((project) => project.id === item.project)?.name || `Project #${item.project}`}</p><p className="mt-2 flex items-center gap-1 text-xs text-slate-400"><CalendarDays size={13} />Due {item.due_date || 'date not set'}</p></div>
    {!mayManage && user.role === 'EMPLOYEE' && <select aria-label={`Update status for ${item.title}`} value={item.status} onChange={(event) => onStatus(item, event.target.value)} className="mt-3 rounded-lg border border-slate-200 px-2 py-2 text-xs sm:mt-0">{(item.status === 'TODO' ? ['TODO', 'IN_PROGRESS'] : item.status === 'IN_PROGRESS' ? ['IN_PROGRESS', 'IN_REVIEW'] : [item.status]).map((status) => <option key={status} value={status}>{displayStatus(status)}</option>)}</select>}
    {mayManage && <div className="mt-3 flex gap-2 sm:mt-0"><button onClick={() => onEdit(item)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold">Edit</button>{item.status === 'TODO' && <button onClick={() => onDelete(item)} className="rounded-lg border border-red-100 px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50">Delete</button>}</div>}
  </article>)}<EmptyState show={!items.length} title="No tasks found" body="Tasks assigned to your workspace will show up here." /></div>
}

function TicketsView({ items, projects, role, onEdit, onDelete, onStatus, onComments }) {
  return <div className="grid gap-4 xl:grid-cols-2">{items.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex items-start justify-between gap-3"><div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-orange-50 text-orange-700"><Ticket size={19} /></span><div><p className="text-xs text-slate-400">Ticket #{item.id}</p><h3 className="font-bold">{item.title}</h3></div></div><StatusPill value={item.status} /></div><p className="mt-3 line-clamp-3 text-sm leading-6 text-slate-600">{item.description}</p><div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500"><span>{projects.find((project) => project.id === item.project)?.name || `Project #${item.project}`}</span><span>·</span><span>{displayStatus(item.priority)} priority</span>{item.deadline_at && <><span>·</span><span>Due {formatDate(item.deadline_at)}</span></>}</div><div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4"><button onClick={() => onComments(item)} className="text-xs font-semibold text-blue-700 hover:underline">View discussion & attachments</button>{['ADMIN', 'PROJECT_MANAGER'].includes(role) && <div className="flex gap-2"><button onClick={() => onEdit(item)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold">Edit</button><button onClick={() => onDelete(item)} className="rounded-lg border border-red-100 px-3 py-2 text-xs font-semibold text-red-600">Delete</button></div>}{role === 'EMPLOYEE' && <select aria-label={`Update ticket ${item.id}`} value={item.status} onChange={(event) => onStatus(item, event.target.value)} className="rounded-lg border border-slate-200 px-2 py-2 text-xs">{(item.status === 'OPEN' ? ['OPEN', 'IN_PROGRESS'] : [item.status]).map((status) => <option key={status} value={status}>{displayStatus(status)}</option>)}</select>}</div></article>)}<EmptyState show={!items.length} title="No support tickets" body="Support requests linked to your projects will appear here." /></div>
}

function NotificationsView({ items, onRead }) {
  return <div className="space-y-3">{items.map((item) => {
    const actorLabel = typeof item.actor === 'string'
      ? item.actor
      : item.actor?.full_name || item.actor?.username || item.actor?.name || item.actor_display || 'System'
    return <article key={item.id} className={`flex gap-4 rounded-2xl border p-4 ${item.is_read ? 'border-slate-200 bg-white' : 'border-blue-100 bg-blue-50/60'}`}><span className={`mt-1 grid h-9 w-9 shrink-0 place-items-center rounded-xl ${item.is_read ? 'bg-slate-100 text-slate-500' : 'bg-blue-100 text-blue-700'}`}><Bell size={17} /></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><h3 className="font-semibold">{item.title || 'Workspace update'}</h3><StatusPill value={item.notification_type || 'UPDATE'} /></div><p className="mt-1 text-sm leading-6 text-slate-600">{item.message}</p><p className="mt-2 text-xs text-slate-400">From {actorLabel} · {formatDate(item.created_at)}</p></div>{!item.is_read && <button onClick={() => onRead(item)} className="self-start rounded-lg p-2 text-blue-700 hover:bg-blue-100" title="Mark as read"><Check size={17} /></button>}</article>
  })}<EmptyState show={!items.length} title="You're all caught up" body="New workspace updates will appear here." /></div>
}

function TimeView({ items, tasks, activeTimer, role, form, setForm, onStart, onStop }) {
  const isEmployee = role === 'EMPLOYEE'
  const availableTasks = tasks.filter((task, index, list) =>
    ['TODO', 'IN_PROGRESS'].includes(task.status) &&
    list.findIndex((entry) => entry.id === task.id) === index
  )
  const runningEntries = items.filter((item) => !item.end_time)
  const completedEntries = items.filter((item) => item.end_time)

  return <div className="space-y-5">
    {isEmployee ? <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-wider text-slate-400">My current session</p><h3 className="mt-1 text-lg font-bold">{activeTimer ? `Tracking ${activeTimer.task_title || `task #${activeTimer.task}`}` : 'No timer running'}</h3><p className="mt-1 text-sm text-slate-500">{activeTimer ? `Started ${formatDate(activeTimer.start_time)}` : 'Choose one of your assigned tasks to start recording time.'}</p></div>{activeTimer ? <button onClick={onStop} className="rounded-xl bg-red-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-red-700">Stop timer</button> : <form onSubmit={onStart} className="flex flex-wrap gap-2"><select required value={form.task || ''} onChange={(event) => setForm((value) => ({ ...value, task: event.target.value }))} className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"><option value="">Select assigned task</option>{availableTasks.map((task) => <option key={task.id} value={task.id}>{task.title || `Task #${task.id}`}</option>)}</select><input value={form.description || ''} onChange={(event) => setForm((value) => ({ ...value, description: event.target.value }))} placeholder="What are you working on?" className="w-52 rounded-xl border border-slate-200 px-3 py-2.5 text-sm" /><button className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white">Start timer</button></form>}</div></section> : <section className="grid gap-3 sm:grid-cols-2"><article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-xs font-bold uppercase tracking-wider text-slate-400">Running timers</p><p className="mt-2 text-2xl font-bold">{runningEntries.length}</p><p className="mt-1 text-sm text-slate-500">Employees currently tracking work</p></article><article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-xs font-bold uppercase tracking-wider text-slate-400">Completed sessions</p><p className="mt-2 text-2xl font-bold">{completedEntries.length}</p><p className="mt-1 text-sm text-slate-500">Recorded employee work sessions</p></article></section>}
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"><div className="border-b border-slate-100 px-5 py-4"><h3 className="font-bold">{isEmployee ? 'My time history' : 'Team time history'}</h3>{!isEmployee && <p className="mt-1 text-xs text-slate-500">View-only monitoring. You cannot start, stop, or modify employee timers.</p>}</div>{items.length ? <div className="divide-y divide-slate-100">{items.map((item) => <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4"><div><p className="font-semibold">{item.task_title || `Task #${item.task}`}</p><p className="mt-1 text-xs text-slate-500">{item.description || 'No description'} · {formatDate(item.start_time)}</p>{!isEmployee && <p className="mt-1 text-xs text-slate-400">Tracked by user #{item.user}</p>}</div><div className="text-right"><p className="text-sm font-bold">{item.duration || (item.end_time ? 'Saved' : 'Running')}</p><p className="text-xs text-slate-400">{item.end_time ? 'Completed' : 'In progress'}</p></div></div>)}</div> : <EmptyState title="No time entries yet" body={isEmployee ? 'Start a timer to record your first work session.' : 'Employee time records for your accessible projects will appear here.'} />}</section>
  </div>
}

function ReportsView({ onDownload }) {
  return <div className="grid gap-4 md:grid-cols-2">
    <ReportCard title="Projects report" description="Export project names, clients, managers, priorities and delivery dates." onClick={() => onDownload('projects')} />
    <ReportCard title="Tasks report" description="Export task ownership, status, priority and due dates." onClick={() => onDownload('tasks')} />
    <ReportCard title="Employee performance report" description="Review each employee's assigned tasks, completion progress and current workload." onClick={() => onDownload('employees/performance')} />
    <ReportCard title="Payment report" description="Export project amounts, paid and pending payments, failed transactions and remaining balances." onClick={() => onDownload('payments')} />
  </div>
}

function ReportCard({ title, description, onClick }) {
  return <article className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"><span className="grid h-12 w-12 place-items-center rounded-xl bg-blue-50 text-blue-700"><FileText size={22} /></span><h3 className="mt-4 text-lg font-bold">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-500">{description}</p><button onClick={onClick} className="mt-5 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"><Download size={16} />Download CSV</button></article>
}

function ActivityView({ items }) {
  return <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"><div className="divide-y divide-slate-100">{items.map((item) => <article key={item.id} className="flex gap-4 p-4 sm:p-5"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-violet-50 text-violet-700"><Activity size={18} /></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><strong className="text-sm">{item.username || 'Workspace member'}</strong><StatusPill value={item.action} /><span className="text-xs text-slate-400">{item.model_name} #{item.object_id}</span></div><p className="mt-1 text-sm text-slate-600">{item.description}</p><p className="mt-2 text-xs text-slate-400">{formatDate(item.created_at)}</p></div></article>)}</div><EmptyState show={!items.length} title="No activity to show" body="Workspace activity will appear here as work changes." /></div>
}

function ResourceFields({ section, form, setForm, projects, clients, users, role, editing }) {
function getLocalToday() {
  const today = new Date()
  const year = today.getFullYear()
  const month = String(today.getMonth() + 1).padStart(2, '0')
  const day = String(today.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

  const field = (name, label, type = 'text', options = null, required = false, hint = '') => <label key={name} className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">{label}{required && <span className="text-red-500"> *</span>}</span>{options ? <select required={required} value={form[name] ?? ''} disabled={editing && name === 'project'} onChange={(event) => setForm((value) => ({ ...value, [name]: event.target.value }))} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm disabled:bg-slate-100"><option value="">Select {label.toLowerCase()}</option>{options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select> : type === 'textarea' ? <textarea required={required} rows={3} value={form[name] ?? ''} onChange={(event) => setForm((value) => ({ ...value, [name]: event.target.value }))} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" /> : <input required={required} type={type} min={type === 'number' ? (name === 'advance_percentage' ? '0.01' : '0') : undefined} max={name === 'advance_percentage' ? '100' : undefined} step={type === 'number' ? '0.01' : undefined} value={form[name] ?? ''} onChange={(event) => setForm((value) => ({ ...value, [name]: event.target.value }))} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" />}{hint && <small className="mt-1 block text-xs text-slate-400">{hint}</small>}</label>
  const clientOptions = clients.filter((item) => item.is_active !== false).map((item) => ({ value: item.id, label: item.name }))
  const projectOptions = projects.map((item) => ({ value: item.id, label: item.name }))
  const employeeOptions = users.filter((item) => (role === 'PROJECT_MANAGER' || item.role === 'EMPLOYEE') && item.is_active !== false).map((item) => ({ value: item.id, label: `${item.first_name ? `${item.first_name} ${item.last_name || ''}`.trim() : item.username}` }))
  const statusFields = (key) => statusOptions[key].map((value) => ({ value, label: displayStatus(value) }))
  const priorityFields = priorityOptions.map((value) => ({ value, label: displayStatus(value) }))
  const projectTypeFields = [
    { value: 'WEB', label: 'Website' },
    { value: 'MOBILE', label: 'Mobile application' },
    { value: 'API', label: 'REST API' },
    { value: 'GAME', label: 'Game development' },
    { value: 'DESKTOP', label: 'Desktop application' },
    { value: 'OTHER', label: 'Other' },
  ]

  if (section === 'clients') return <div className="grid gap-3 sm:grid-cols-2">{field('name', 'Organization name', 'text', null, true)}{field('contact_person', 'Contact person')}{field('email', 'Email', 'email')}{field('phone', 'Phone')}{field('address', 'Address', 'textarea')}{field('description', 'Notes', 'textarea')}{editing && field('is_active', 'Account status', 'text', [{ value: true, label: 'Active' }, { value: false, label: 'Inactive' }])}</div>
  if (section === 'join-requests') return <div className="space-y-3">{field('client', 'Company', 'text', clientOptions, true, 'Choose your company from the active organization list.')}</div>
  if (section === 'projects') return <div className="grid gap-3 sm:grid-cols-2">{field('name', 'Project name', 'text', null, true)}{field('project_type', 'Project type', 'text', projectTypeFields, true)}{role === 'ADMIN' ? <label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Client company <span className="text-red-500">*</span></span><select required value={form.client ?? ''} onChange={(event) => setForm((value) => ({ ...value, client: event.target.value, client_user: '' }))} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"><option value="">Select client company</option>{clientOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label> : field('client', 'Client', 'text', clientOptions, true)}{role === 'ADMIN' && <label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Client user <span className="text-red-500">*</span></span><select required value={form.client_user ?? ''} onChange={(event) => setForm((value) => ({ ...value, client_user: event.target.value }))} disabled={!form.client} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm disabled:bg-slate-100"><option value="">Select client user</option>{users.filter((item) => item.role === 'CLIENT' && item.is_active !== false && String(item.client) === String(form.client)).map((item) => <option key={item.id} value={item.id}>{[item.first_name, item.last_name].filter(Boolean).join(' ') || item.username} ({item.email})</option>)}</select><small className="mt-1 block text-xs text-slate-400">Only active Client users belonging to the selected company are listed.</small></label>}{role === 'ADMIN' && field('project_manager', 'Project manager', 'text', users.filter((item) => item.role === 'PROJECT_MANAGER' && item.is_active).map((item) => ({ value: item.id, label: item.first_name ? `${item.first_name} ${item.last_name}` : item.username })), true)}{field('start_date', 'Start date', 'date', null, true)}{field('deadline', 'Deadline', 'date', null, true)}{field('status', 'Status', 'text', statusFields('projects'))}{field('priority', 'Priority', 'text', priorityFields)}{role === 'ADMIN' && field('total_amount', 'Project amount (NPR)', 'number', null, true, 'Set the agreed project amount. Enter 0 if this project is not billable.')}{role === 'ADMIN' && field('advance_percentage', 'Advance payment (%)', 'number', null, true, 'Percentage requested before work begins. Use a value above 0 and up to 100.')}{['ADMIN', 'PROJECT_MANAGER'].includes(role) && editing && <label className="block sm:col-span-2"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Assign employees to this project</span><select multiple value={(form.employees || []).map(String)} onChange={(event) => setForm((value) => ({ ...value, employees: Array.from(event.target.selectedOptions, (option) => Number(option.value)) }))} className="min-h-36 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm">{employeeOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select><small className="mt-1 block text-xs text-slate-400">Select one or more active employees. Hold Command (Mac) or Ctrl (Windows) to select multiple employees.</small></label>}<div className="sm:col-span-2">{field('description', 'Description', 'textarea')}</div></div>
  if (section === 'tasks') return <div className="grid gap-3 sm:grid-cols-2">{!editing && field('project', 'Project', 'text', projectOptions, true)}{field('title', 'Task title', 'text', null, true)}{field('due_date', 'Due date', 'date', null, true)}{field('status', 'Status', 'text', statusFields('tasks'))}{field('priority', 'Priority', 'text', priorityFields)}{['ADMIN', 'PROJECT_MANAGER'].includes(role) && field('assigned_to', 'Assign employee (optional)', 'text', employeeOptions)}<div className="sm:col-span-2">{field('description', 'Description', 'textarea')}</div></div>
  if (section === 'tickets') return <div className="grid gap-3 sm:grid-cols-2">{!editing && field('project', 'Project', 'text', projectOptions, true)}{field('title', 'Ticket title', 'text', null, true)}{field('status', 'Status', 'text', statusFields('tickets'))}{field('priority', 'Priority', 'text', priorityFields)}{['ADMIN', 'PROJECT_MANAGER'].includes(role) && field('assigned_to', 'Assign to (optional)', 'text', employeeOptions)}<div className="sm:col-span-2">{field('description', 'Description', 'textarea', null, true)}</div></div>
  if (section === 'requests') return <div className="grid gap-3 sm:grid-cols-2">{field('name', 'Project name', 'text', null, true)}{field('project_type', 'Project type', 'text', projectTypeFields, true)}<label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">Expected start <span className="text-red-500">*</span></span><input required type="date" min={getLocalToday()} value={form.expected_start_date ?? ''} onChange={(event) => setForm((value) => ({ ...value, expected_start_date: event.target.value }))} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm" /></label>{field('expected_deadline', 'Expected deadline', 'date', null, true)}<div className="sm:col-span-2">{field('description', 'Project overview', 'textarea', null, true)}{field('requirements', 'Requirements', 'textarea')}</div></div>
  return null
}

function DetailField({ label, value }) {
  return <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{label}</p><p className="mt-1 text-sm font-medium text-slate-700">{value || '—'}</p></div>
}

function StatusPill({ value }) {
  const normalized = value || 'UNKNOWN'
  const color = ['COMPLETED', 'RESOLVED', 'APPROVED', 'ACTIVE', 'LOW'].includes(normalized) ? 'bg-emerald-50 text-emerald-700' :
    ['IN_PROGRESS', 'PLANNING', 'PENDING', 'MEDIUM', 'PROJECT', 'UPDATE'].includes(normalized) ? 'bg-blue-50 text-blue-700' :
      ['URGENT', 'REJECTED', 'CANCELLED', 'INACTIVE'].includes(normalized) ? 'bg-red-50 text-red-700' :
        ['HIGH', 'NEEDS_INFORMATION', 'IN_REVIEW', 'ON_HOLD'].includes(normalized) ? 'bg-amber-50 text-amber-800' : 'bg-slate-100 text-slate-600'
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide ${color}`}>{displayStatus(normalized)}</span>
}

function EmptyState({ show, title, body }) {
  if (!show) return null
  return <div className="col-span-full rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center"><span className="mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-slate-100 text-slate-400"><BriefcaseBusiness size={21} /></span><h3 className="mt-4 font-bold">{title}</h3><p className="mt-1 text-sm text-slate-500">{body}</p></div>
}

function Modal({ title, subtitle, onClose, children }) {
  return <div className="fixed inset-0 z-[60] grid place-items-center overflow-y-auto bg-slate-950/50 p-4 backdrop-blur-sm" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}><section role="dialog" aria-modal="true" aria-label={title} className="my-8 w-full max-w-2xl rounded-2xl bg-white p-5 shadow-2xl sm:p-7"><div className="mb-5 flex items-start justify-between gap-4"><div><h2 className="text-xl font-bold">{title}</h2>{subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}</div><button onClick={onClose} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Close dialog"><X size={19} /></button></div>{children}</section></div>
}

function LoadingState({ label }) {
  return <div className="flex min-h-[260px] flex-col items-center justify-center rounded-2xl border border-slate-200 bg-white"><RefreshCw size={26} className="animate-spin text-blue-600" /><p className="mt-3 text-sm text-slate-500">{label}</p></div>
}

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString([], { dateStyle: 'medium', timeStyle: value.includes('T') ? 'short' : undefined })
}

export default Workspace
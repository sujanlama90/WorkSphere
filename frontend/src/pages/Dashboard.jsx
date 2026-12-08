import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUpRight,
  BriefcaseBusiness,
  FileText,
  CalendarClock,
  CheckCircle2,
  Clock3,
  FolderKanban,
  Plus,
  RefreshCw,
  Sparkles,
  Ticket,
  TrendingUp,
  Users,
} from 'lucide-react'
import api from '../api/axios'

const listData = (payload) => Array.isArray(payload) ? payload : payload?.results || []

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
const formatLabel = (value) => (value || '—').replaceAll('_', ' ')
const formatDate = (value) => {
  if (!value) return 'No deadline'
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric' }).format(new Date(value))
}
const greeting = () => {
  const hour = new Date().getHours()
  return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
}

const roleCopy = {
  ADMIN: { title: 'Your workspace at a glance', description: 'A clear view of your organization, projects and delivery activity.', primary: 'Manage users', path: '/admin/users' },
  PROJECT_MANAGER: { title: 'Keep every project moving', description: 'Your projects, team workload and delivery priorities in one place.', primary: 'View my projects', path: '/manager/my-projects' },
  EMPLOYEE: { title: 'Make today a productive one', description: 'Focus on assigned work, upcoming deadlines and your team updates.', primary: 'View my tasks', path: '/employee/my-tasks' },
  CLIENT: { title: 'Your projects, all in one place', description: 'Follow delivery progress, stay informed and reach your project team.', primary: 'View projects', path: '/workspace/projects' },
}

const metricConfig = [
  { key: 'total_projects', label: 'Total projects', icon: FolderKanban, color: 'blue', roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
  { key: 'active_projects', label: 'Active projects', icon: TrendingUp, color: 'violet', roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
  { key: 'total_tasks', label: 'Total tasks', icon: CheckCircle2, color: 'emerald', roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
  { key: 'pending_tasks', label: 'Pending tasks', icon: Clock3, color: 'amber', roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE'] },
  { key: 'overdue_tasks', label: 'Overdue tasks', icon: CalendarClock, color: 'rose', roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE'] },
  { key: 'total_clients', label: 'Client organizations', icon: Users, color: 'amber', roles: ['ADMIN', 'PROJECT_MANAGER'] },
  { key: 'total_employees', label: 'Active employees', icon: Users, color: 'violet', roles: ['ADMIN', 'PROJECT_MANAGER'] },
  { key: 'total_project_managers', label: 'Project managers', icon: BriefcaseBusiness, color: 'cyan', roles: ['ADMIN'] },
  { key: 'completed_projects', label: 'Completed projects', icon: BriefcaseBusiness, color: 'cyan', roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
]

const metricColors = {
  blue: 'bg-blue-50 text-blue-700 ring-blue-100',
  violet: 'bg-violet-50 text-violet-700 ring-violet-100',
  emerald: 'bg-emerald-50 text-emerald-700 ring-emerald-100',
  rose: 'bg-rose-50 text-rose-700 ring-rose-100',
  amber: 'bg-amber-50 text-amber-700 ring-amber-100',
  cyan: 'bg-cyan-50 text-cyan-700 ring-cyan-100',
}

function StatusBadge({ value }) {
  const styles = {
    IN_PROGRESS: 'bg-blue-50 text-blue-700 ring-blue-100',
    PLANNING: 'bg-violet-50 text-violet-700 ring-violet-100',
    COMPLETED: 'bg-emerald-50 text-emerald-700 ring-emerald-100',
    ON_HOLD: 'bg-amber-50 text-amber-700 ring-amber-100',
    CANCELLED: 'bg-slate-100 text-slate-600 ring-slate-200',
    TODO: 'bg-slate-100 text-slate-600 ring-slate-200',
    IN_REVIEW: 'bg-violet-50 text-violet-700 ring-violet-100',
    OPEN: 'bg-amber-50 text-amber-700 ring-amber-100',
  }
  return <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide ring-1 ring-inset ${styles[value] || 'bg-slate-100 text-slate-600 ring-slate-200'}`}>{formatLabel(value)}</span>
}

function MetricCard({ metric, value }) {
  const Icon = metric.icon
  return (
    <article className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_2px_12px_rgba(15,23,42,.03)] transition hover:-translate-y-0.5 hover:shadow-lg hover:shadow-slate-200/50">
      <div className="flex items-start justify-between gap-3">
        <p className="text-xs font-semibold text-slate-500">{metric.label}</p>
        <span className={`grid h-10 w-10 place-items-center rounded-xl ring-1 ring-inset ${metricColors[metric.color]}`}><Icon size={19} /></span>
      </div>
      <p className="mt-4 text-3xl font-bold tracking-tight text-slate-950 tabular-nums">{value ?? '—'}</p>
      <p className="mt-1 text-[11px] text-slate-400">Live workspace data</p>
    </article>
  )
}

function Dashboard() {
  const [user, setUser] = useState(null)
  const [stats, setStats] = useState(null)
  const [projects, setProjects] = useState([])
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async (quiet = false) => {
    if (quiet) setRefreshing(true)
    else setLoading(true)
    setError('')
    try {
      const profileResponse = await api.get('auth/profile/')
      const profile = profileResponse.data
      setUser(profile)
      const requests = [
        api.get('dashboard/'),
        fetchAllPages('projects/'),
      ]
      if (profile.role !== 'CLIENT') requests.push(fetchAllPages('tasks/'))
      const results = await Promise.allSettled(requests)
      if (results[0].status === 'fulfilled') setStats(results[0].value.data)
      else throw results[0].reason
      if (results[1].status === 'fulfilled') setProjects(results[1].value)
      else setProjects([])
      if (profile.role !== 'CLIENT' && results[2]?.status === 'fulfilled') setTasks(results[2].value)
      else setTasks([])
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'We could not load your dashboard. Please try again.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    Promise.resolve().then(loadDashboard)
  }, [loadDashboard])

  const copy = user?.role === 'CLIENT' && !user.client
    ? { title: 'Join your company workspace', description: 'Request access to your organization to start following projects and working with your team.', primary: 'Request company access', path: '/workspace/join-requests' }
    : roleCopy[user?.role] || roleCopy.CLIENT
  const metrics = useMemo(() => metricConfig.filter((metric) => metric.roles.includes(user?.role)), [user])
  const displayName = [user?.first_name, user?.last_name].filter(Boolean).join(' ') || user?.username || 'there'
  const recentProjects = projects.slice(0, 4)
  const recentTasks = tasks.slice(0, 5)

  if (loading) {
    return <div className="space-y-6"><div className="h-40 animate-pulse rounded-3xl bg-slate-200/70" /><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[1,2,3,4].map((item) => <div key={item} className="h-32 animate-pulse rounded-2xl bg-white" />)}</div></div>
  }

  return (
    <div className="space-y-7">
      <section className="relative overflow-hidden rounded-[28px] bg-gradient-to-br from-[#142b57] via-[#1d4381] to-[#315ec5] px-6 py-7 text-white shadow-xl shadow-blue-950/10 sm:px-9 sm:py-9">
        <div className="pointer-events-none absolute -right-12 -top-24 h-72 w-72 rounded-full border border-white/10" />
        <div className="pointer-events-none absolute -right-2 -top-12 h-52 w-52 rounded-full border border-white/10" />
        <div className="pointer-events-none absolute -bottom-24 right-1/3 h-48 w-48 rounded-full bg-sky-300/10 blur-3xl" />
        <div className="relative flex flex-wrap items-end justify-between gap-6">
          <div className="max-w-2xl">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1.5 text-[10px] font-bold uppercase tracking-[.17em] text-blue-100"><Sparkles size={13} /> {greeting()}, {displayName}</div>
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">{copy.title}</h2>
            <p className="mt-2 max-w-xl text-sm leading-6 text-blue-100/80">{copy.description}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => loadDashboard(true)} disabled={refreshing} className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-white/15 disabled:opacity-60"><RefreshCw size={15} className={refreshing ? 'animate-spin' : ''} /> Refresh</button>
            <Link to={copy.path} className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-xs font-bold text-blue-800 shadow-lg shadow-blue-950/10 transition hover:bg-blue-50">{copy.primary}<ArrowUpRight size={15} /></Link>
          </div>
        </div>
        <div className="relative mt-7 flex flex-wrap gap-x-7 gap-y-2 border-t border-white/15 pt-5 text-[11px] text-blue-100/80">
          <span className="inline-flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-emerald-300" /> Workspace is up to date</span>
          <span className="inline-flex items-center gap-2"><Clock3 size={13} /> {new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'long', day: 'numeric' }).format(new Date())}</span>
        </div>
      </section>

      {error && <div role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      <section>
        <div className="mb-4 flex items-end justify-between gap-3"><div><h3 className="text-base font-bold text-slate-900">Workspace overview</h3><p className="mt-1 text-xs text-slate-500">Key numbers based on your account permissions.</p></div><span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Overview</span></div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">{metrics.map((metric) => <MetricCard key={metric.key} metric={metric} value={stats?.[metric.key]} />)}</div>
      </section>

      <div className="grid gap-6 2xl:grid-cols-[1.35fr_1fr]">
        <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-[0_2px_12px_rgba(15,23,42,.03)]">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4 sm:px-6"><div><h3 className="text-sm font-bold text-slate-900">Recent projects</h3><p className="mt-1 text-[11px] text-slate-500">Projects visible to your account</p></div><Link to="/workspace/projects" className="inline-flex items-center gap-1 text-xs font-bold text-blue-700 hover:text-blue-800">View all <ArrowUpRight size={14} /></Link></div>
          {recentProjects.length ? <div className="divide-y divide-slate-100">{recentProjects.map((project) => <Link key={project.id} to="/workspace/projects" className="flex items-center gap-3 px-5 py-4 transition hover:bg-slate-50 sm:px-6"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-700"><FolderKanban size={18} /></span><span className="min-w-0 flex-1"><strong className="block truncate text-xs font-semibold text-slate-800">{project.name}</strong><small className="mt-1 block truncate text-[10px] text-slate-400">{project.client_name || project.client || 'Project'} · {project.deadline ? `Due ${formatDate(project.deadline)}` : 'No deadline set'}</small></span><StatusBadge value={project.status} /></Link>)}</div> : <div className="px-6 py-12 text-center"><FolderKanban size={25} className="mx-auto text-slate-300" /><p className="mt-3 text-xs font-semibold text-slate-600">No projects to show yet</p><p className="mt-1 text-[11px] text-slate-400">Your projects will appear here when available.</p></div>}
        </section>

        <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-[0_2px_12px_rgba(15,23,42,.03)]">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4 sm:px-6"><div><h3 className="text-sm font-bold text-slate-900">Task focus</h3><p className="mt-1 text-[11px] text-slate-500">A quick look at current work</p></div><Link to={user?.role === 'EMPLOYEE' ? '/employee/my-tasks' : '/workspace/tasks'} className="inline-flex items-center gap-1 text-xs font-bold text-blue-700 hover:text-blue-800">View tasks <ArrowUpRight size={14} /></Link></div>
          {user?.role === 'CLIENT' ? <div className="px-6 py-10 text-center"><Ticket size={24} className="mx-auto text-slate-300" /><p className="mt-3 text-xs font-semibold text-slate-600">Need a hand?</p><p className="mt-1 text-[11px] text-slate-400">Create or follow a support ticket with your project team.</p><Link to="/workspace/tickets" className="mt-4 inline-flex items-center gap-2 rounded-lg bg-blue-50 px-3 py-2 text-xs font-bold text-blue-700">Open support tickets <ArrowUpRight size={14} /></Link></div> : recentTasks.length ? <div className="divide-y divide-slate-100">{recentTasks.map((task) => <Link key={task.id} to={user?.role === 'EMPLOYEE' ? '/employee/my-tasks' : '/workspace/tasks'} className="flex items-center gap-3 px-5 py-3.5 transition hover:bg-slate-50 sm:px-6"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><CheckCircle2 size={17} /></span><span className="min-w-0 flex-1"><strong className="block truncate text-xs font-semibold text-slate-800">{task.title}</strong><small className="mt-1 block text-[10px] text-slate-400">{task.due_date ? `Due ${formatDate(task.due_date)}` : 'No due date'}</small></span><StatusBadge value={task.status} /></Link>)}</div> : <div className="px-6 py-12 text-center"><CheckCircle2 size={25} className="mx-auto text-slate-300" /><p className="mt-3 text-xs font-semibold text-slate-600">No tasks to show</p><p className="mt-1 text-[11px] text-slate-400">New assigned tasks will appear here.</p></div>}
        </section>
      </div>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {(user?.role === 'ADMIN' ? [
          { label: 'Review project requests', detail: 'Review new client briefs', path: '/workspace/requests', icon: FileText },
          { label: 'Manage your team', detail: 'Users and access roles', path: '/admin/users', icon: Users },
          { label: 'Client directory', detail: 'Organizations and contacts', path: '/workspace/clients', icon: BriefcaseBusiness },
          { label: 'Workspace reports', detail: 'Export business reports', path: '/workspace/reports', icon: TrendingUp },
        ] : user?.role === 'PROJECT_MANAGER' ? [
          { label: 'My projects', detail: 'Review project progress', path: '/manager/my-projects', icon: FolderKanban },
          { label: 'Manage tasks', detail: 'Plan and assign work', path: '/workspace/tasks', icon: CheckCircle2 },
          { label: 'Track time', detail: 'Review working sessions', path: '/workspace/time', icon: Clock3 },
          { label: 'Reports', detail: 'Project performance', path: '/workspace/reports', icon: TrendingUp },
        ] : user?.role === 'EMPLOYEE' ? [
          { label: 'My tasks', detail: 'Update assigned work', path: '/employee/my-tasks', icon: CheckCircle2 },
          { label: 'My projects', detail: 'See your project teams', path: '/workspace/projects', icon: FolderKanban },
          { label: 'Time tracking', detail: 'Record your working time', path: '/workspace/time', icon: Clock3 },
          { label: 'Notifications', detail: 'Catch up on updates', path: '/workspace/notifications', icon: Ticket },
        ] : user?.role === 'CLIENT' && !user.client ? [
          { label: 'Request company access', detail: 'Join your organization workspace', path: '/workspace/join-requests', icon: Users },
          { label: 'Notifications', detail: 'Read account updates', path: '/workspace/notifications', icon: Ticket },
          { label: 'My profile', detail: 'Update your account details', path: '/profile', icon: BriefcaseBusiness },
        ] : [
          { label: 'My projects', detail: 'Track delivery progress', path: '/workspace/projects', icon: FolderKanban },
          { label: 'New project request', detail: 'Share a new project brief', path: '/workspace/requests', icon: Plus },
          { label: 'Support tickets', detail: 'Get help from your team', path: '/workspace/tickets', icon: Ticket },
          { label: 'Notifications', detail: 'Read project updates', path: '/workspace/notifications', icon: Clock3 },
        ]).map((item) => {
          const Icon = item.icon
          return <Link key={item.label} to={item.path} className="group flex items-center gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 transition hover:-translate-y-0.5 hover:border-blue-200 hover:shadow-lg hover:shadow-slate-200/50"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-slate-50 text-slate-600 transition group-hover:bg-blue-50 group-hover:text-blue-700"><Icon size={18} /></span><span className="min-w-0 flex-1"><strong className="block text-xs font-bold text-slate-800">{item.label}</strong><small className="mt-1 block text-[10px] text-slate-400">{item.detail}</small></span><ArrowUpRight size={15} className="text-slate-300 transition group-hover:text-blue-600" /></Link>
        })}
      </section>
    </div>
  )
}

export default Dashboard

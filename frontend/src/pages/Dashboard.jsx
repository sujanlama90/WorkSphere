import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BriefcaseBusiness,
  CalendarClock,
  CheckCircle2,
  Clock3,
  FileText,
  FolderKanban,
  RefreshCw,
  Ticket,
  TrendingUp,
  Users,
} from 'lucide-react'
import api from '../api/axios'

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

const greeting = () => {
  const hour = new Date().getHours()
  return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
}

const formatDate = (value) => {
  if (!value) return 'No deadline'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'No deadline'
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric' }).format(date)
}

const roleCopy = {
  ADMIN: {
    title: 'Your workspace, at a glance',
    description: 'Keep track of projects, people and the work moving across your organization.',
    primary: 'Review project requests',
    path: '/workspace/requests',
    projectsPath: '/workspace/projects',
    tasksPath: '/workspace/tasks',
  },
  PROJECT_MANAGER: {
    title: 'Keep your projects moving',
    description: 'See project progress, team workload and the tasks that need your attention.',
    primary: 'View my projects',
    path: '/manager/my-projects',
    projectsPath: '/manager/my-projects',
    tasksPath: '/workspace/tasks',
  },
  EMPLOYEE: {
    title: 'Make today count',
    description: 'Focus on your assigned work, upcoming deadlines and daily progress.',
    primary: 'Open my tasks',
    path: '/employee/my-tasks',
    projectsPath: '/workspace/projects',
    tasksPath: '/employee/my-tasks',
  },
  CLIENT: {
    title: 'Your projects, made clear',
    description: 'Follow progress, review deliverables and stay connected with your project team.',
    primary: 'View my projects',
    path: '/workspace/projects',
    projectsPath: '/workspace/projects',
    tasksPath: '/client/my-tasks',
  },
}

const metricConfig = {
  ADMIN: [
    { key: 'total_projects', label: 'Total projects', icon: FolderKanban, tone: 'blue' },
    { key: 'active_projects', label: 'In progress', icon: TrendingUp, tone: 'violet' },
    { key: 'total_tasks', label: 'Total tasks', icon: CheckCircle2, tone: 'green' },
    { key: 'total_clients', label: 'Client organizations', icon: Users, tone: 'amber' },
  ],
  PROJECT_MANAGER: [
    { key: 'total_projects', label: 'My projects', icon: FolderKanban, tone: 'blue' },
    { key: 'active_projects', label: 'In progress', icon: TrendingUp, tone: 'violet' },
    { key: 'total_tasks', label: 'Team tasks', icon: CheckCircle2, tone: 'green' },
    { key: 'pending_tasks', label: 'To do', icon: Clock3, tone: 'amber' },
  ],
  EMPLOYEE: [
    { key: 'total_tasks', label: 'Assigned tasks', icon: CheckCircle2, tone: 'blue' },
    { key: 'pending_tasks', label: 'To do', icon: Clock3, tone: 'amber' },
    { key: 'in_progress_tasks', label: 'In progress', icon: TrendingUp, tone: 'violet' },
    { key: 'overdue_tasks', label: 'Overdue', icon: CalendarClock, tone: 'rose' },
  ],
  CLIENT: [
    { key: 'total_projects', label: 'My projects', icon: FolderKanban, tone: 'blue' },
    { key: 'active_projects', label: 'In progress', icon: TrendingUp, tone: 'violet' },
    { key: 'completed_projects', label: 'Completed', icon: CheckCircle2, tone: 'green' },
    { key: 'total_tasks', label: 'Project tasks', icon: FileText, tone: 'amber' },
  ],
}

const metricTones = {
  blue: 'bg-blue-50 text-blue-700',
  violet: 'bg-violet-50 text-violet-700',
  green: 'bg-emerald-50 text-emerald-700',
  amber: 'bg-amber-50 text-amber-700',
  rose: 'bg-rose-50 text-rose-700',
}

function StatusBadge({ value }) {
  const styles = {
    IN_PROGRESS: 'bg-blue-50 text-blue-700',
    PLANNING: 'bg-violet-50 text-violet-700',
    COMPLETED: 'bg-emerald-50 text-emerald-700',
    ON_HOLD: 'bg-amber-50 text-amber-800',
    CANCELLED: 'bg-slate-100 text-slate-600',
    TODO: 'bg-slate-100 text-slate-600',
    IN_REVIEW: 'bg-violet-50 text-violet-700',
    OPEN: 'bg-amber-50 text-amber-800',
  }
  const label = (value || 'Unknown').replaceAll('_', ' ').toLowerCase()
  return <span className={`inline-flex shrink-0 items-center rounded-full px-2.5 py-1 text-[11px] font-semibold capitalize ${styles[value] || 'bg-slate-100 text-slate-600'}`}>{label}</span>
}

function MetricCard({ metric, value }) {
  const Icon = metric.icon
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm shadow-slate-900/[.025]">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium text-slate-600">{metric.label}</p>
        <span className={`grid h-10 w-10 place-items-center rounded-xl ${metricTones[metric.tone]}`}><Icon size={19} strokeWidth={1.9} /></span>
      </div>
      <p className="mt-4 text-[30px] font-semibold leading-none tracking-tight text-slate-950 tabular-nums">{value ?? '—'}</p>
      <p className="mt-2 text-xs text-slate-400">Based on your workspace</p>
    </article>
  )
}

function SectionHeading({ title, description, action, to }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 className="text-base font-semibold tracking-tight text-slate-900">{title}</h2>
        {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
      </div>
      {action && <Link to={to} className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-700 transition hover:text-blue-800">{action}<ArrowRight size={15} /></Link>}
    </div>
  )
}

function EmptyState({ icon: Icon, title, description, action, to }) {
  return (
    <div className="flex flex-col items-center px-5 py-10 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-2xl bg-slate-100 text-slate-500"><Icon size={22} /></span>
      <h3 className="mt-3 text-sm font-semibold text-slate-800">{title}</h3>
      <p className="mt-1 max-w-sm text-sm leading-6 text-slate-500">{description}</p>
      {action && <Link to={to} className="mt-4 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3.5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700">{action}<ArrowRight size={15} /></Link>}
    </div>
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
      const requests = [api.get('dashboard/'), fetchAllPages('projects/')]
      if (profile.role !== 'CLIENT') requests.push(fetchAllPages('tasks/'))
      const results = await Promise.allSettled(requests)
      if (results[0].status === 'fulfilled') setStats(results[0].value.data)
      else throw results[0].reason
      setProjects(results[1].status === 'fulfilled' ? results[1].value : [])
      setTasks(profile.role !== 'CLIENT' && results[2]?.status === 'fulfilled' ? results[2].value : [])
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

  const displayName = [user?.first_name, user?.last_name].filter(Boolean).join(' ') || user?.username || 'there'
  const hasCompany = user?.role !== 'CLIENT' || Boolean(user?.client)
  const copy = user?.role === 'CLIENT' && !user.client
    ? {
        title: 'Connect your company workspace',
        description: 'Request access to your organization to start viewing projects and updates.',
        primary: 'Request company access',
        path: '/workspace/join-requests',
        projectsPath: '/workspace/projects',
        tasksPath: '/client/my-tasks',
      }
    : roleCopy[user?.role] || roleCopy.CLIENT
  const metrics = useMemo(() => metricConfig[user?.role] || [], [user])
  const recentProjects = projects.slice(0, 4)
  const recentTasks = tasks.slice(0, 5)
  const projectLabel = user?.role === 'PROJECT_MANAGER' ? 'My projects' : user?.role === 'CLIENT' ? 'Your projects' : 'Recent projects'
  const taskLabel = user?.role === 'EMPLOYEE' ? 'My tasks' : 'Task focus'

  if (loading) {
    return (
      <div className="space-y-6" aria-label="Loading dashboard">
        <div className="h-44 animate-pulse rounded-2xl bg-slate-200/70" />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[1, 2, 3, 4].map((item) => <div key={item} className="h-32 animate-pulse rounded-2xl bg-white" />)}</div>
        <div className="grid gap-5 xl:grid-cols-2"><div className="h-72 animate-pulse rounded-2xl bg-white" /><div className="h-72 animate-pulse rounded-2xl bg-white" /></div>
      </div>
    )
  }

  return (
    <div className="ws-dashboard space-y-8">
      <section className="flex flex-col gap-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm shadow-slate-900/[.025] sm:flex-row sm:items-center sm:justify-between sm:p-7">
        <div className="min-w-0">
          <p className="text-sm font-medium text-blue-700">{greeting()}</p>
          <h2 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950 sm:text-[28px]">Welcome back, {displayName}</h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">{copy.description}</p>
          <p className="mt-3 text-xs font-medium text-slate-400">{new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }).format(new Date())}</p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <button onClick={() => loadDashboard(true)} disabled={refreshing} className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 px-3.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60">
            <RefreshCw size={15} className={refreshing ? 'animate-spin' : ''} /> Refresh
          </button>
          <Link to={copy.path} className="inline-flex h-10 items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700">
            {copy.primary}<ArrowRight size={16} />
          </Link>
        </div>
      </section>

      {error && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

      {hasCompany && (
        <section>
          <SectionHeading title="Your overview" description="A quick summary of what is happening in your workspace." />
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {metrics.map((metric) => <MetricCard key={metric.key} metric={metric} value={stats?.[metric.key]} />)}
          </div>
        </section>
      )}

      {!hasCompany ? (
        <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
          <EmptyState
            icon={Users}
            title="Your company workspace is not connected yet"
            description="Send a company access request. Once it is approved, your projects and updates will appear here."
            action="Request company access"
            to="/workspace/join-requests"
          />
        </section>
      ) : (
        <div className="grid gap-5 xl:grid-cols-2">
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm shadow-slate-900/[.025]">
            <div className="border-b border-slate-100 px-5 py-4 sm:px-6">
              <SectionHeading title={projectLabel} description="Projects available to your account." action="View all" to={copy.projectsPath} />
            </div>
            {recentProjects.length ? (
              <div className="divide-y divide-slate-100">
                {recentProjects.map((project) => (
                  <Link key={project.id} to={copy.projectsPath} className="flex items-center gap-3 px-5 py-4 transition hover:bg-slate-50 sm:px-6">
                    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-700"><FolderKanban size={18} /></span>
                    <span className="min-w-0 flex-1">
                      <strong className="block truncate text-sm font-semibold text-slate-800">{project.name}</strong>
                      <small className="mt-1 block truncate text-xs text-slate-500">{project.client_name || 'Project'} · Due {formatDate(project.deadline)}</small>
                    </span>
                    <StatusBadge value={project.status} />
                  </Link>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={FolderKanban}
                title="No projects yet"
                description={user?.role === 'CLIENT' ? 'Your assigned projects will appear here once they are ready.' : 'Projects you can access will appear here.'}
                action={user?.role === 'CLIENT' ? 'Submit a project request' : undefined}
                to="/workspace/requests"
              />
            )}
          </section>

          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm shadow-slate-900/[.025]">
            <div className="border-b border-slate-100 px-5 py-4 sm:px-6">
              <SectionHeading title={taskLabel} description="Work that may need your attention." action={user?.role === 'CLIENT' ? 'Support tickets' : 'View tasks'} to={user?.role === 'CLIENT' ? '/workspace/tickets' : copy.tasksPath} />
            </div>
            {user?.role === 'CLIENT' ? (
              <EmptyState icon={Ticket} title="Stay in touch with your team" description="Create a support ticket if you need help or want to ask a question about a project." action="Open support tickets" to="/workspace/tickets" />
            ) : recentTasks.length ? (
              <div className="divide-y divide-slate-100">
                {recentTasks.map((task) => (
                  <Link key={task.id} to={copy.tasksPath} className="flex items-center gap-3 px-5 py-3.5 transition hover:bg-slate-50 sm:px-6">
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><CheckCircle2 size={17} /></span>
                    <span className="min-w-0 flex-1">
                      <strong className="block truncate text-sm font-semibold text-slate-800">{task.title}</strong>
                      <small className="mt-1 block text-xs text-slate-500">Due {formatDate(task.due_date)}</small>
                    </span>
                    <StatusBadge value={task.status} />
                  </Link>
                ))}
              </div>
            ) : (
              <EmptyState icon={CheckCircle2} title="Nothing needs your attention" description="New tasks assigned to you or your team will appear here." />
            )}
          </section>
        </div>
      )}

      <section>
        <SectionHeading title="Quick access" description="Go straight to the things you use most." />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {(!hasCompany ? [
            { label: 'Company access', detail: 'Request to join your organization', path: '/workspace/join-requests', icon: Users },
            { label: 'Notifications', detail: 'Read account updates', path: '/workspace/notifications', icon: Ticket },
            { label: 'My profile', detail: 'Manage your account details', path: '/profile', icon: BriefcaseBusiness },
          ] : user?.role === 'ADMIN' ? [
            { label: 'Review requests', detail: 'Review new project briefs', path: '/workspace/requests', icon: FileText },
            { label: 'Manage users', detail: 'People and account access', path: '/admin/users', icon: Users },
            { label: 'Client directory', detail: 'Organizations and contacts', path: '/workspace/clients', icon: BriefcaseBusiness },
            { label: 'Reports', detail: 'Export workspace summaries', path: '/workspace/reports', icon: TrendingUp },
          ] : user?.role === 'PROJECT_MANAGER' ? [
            { label: 'My projects', detail: 'Review project progress', path: '/manager/my-projects', icon: FolderKanban },
            { label: 'Manage tasks', detail: 'Plan and assign work', path: '/workspace/tasks', icon: CheckCircle2 },
            { label: 'Time tracking', detail: 'Review team sessions', path: '/workspace/time', icon: Clock3 },
            { label: 'Reports', detail: 'Review project performance', path: '/workspace/reports', icon: TrendingUp },
          ] : user?.role === 'EMPLOYEE' ? [
            { label: 'My tasks', detail: 'Update assigned work', path: '/employee/my-tasks', icon: CheckCircle2 },
            { label: 'My projects', detail: 'See your project teams', path: '/workspace/projects', icon: FolderKanban },
            { label: 'Time tracking', detail: 'Record working time', path: '/workspace/time', icon: Clock3 },
            { label: 'Notifications', detail: 'Catch up on updates', path: '/workspace/notifications', icon: Ticket },
          ] : [
            { label: 'My projects', detail: 'Track project progress', path: '/workspace/projects', icon: FolderKanban },
            { label: 'Project request', detail: 'Share a new project brief', path: '/workspace/requests', icon: FileText },
            { label: 'Support tickets', detail: 'Get help from your team', path: '/workspace/tickets', icon: Ticket },
            { label: 'Deliverables', detail: 'View shared project files', path: '/workspace/deliverables', icon: BriefcaseBusiness },
          ]).map((item) => {
            const Icon = item.icon
            return (
              <Link key={item.label} to={item.path} className="group flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 transition hover:border-blue-200 hover:bg-blue-50/40">
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-600 transition group-hover:bg-blue-100 group-hover:text-blue-700"><Icon size={18} /></span>
                <span className="min-w-0 flex-1"><strong className="block text-sm font-semibold text-slate-800">{item.label}</strong><small className="mt-1 block text-xs text-slate-500">{item.detail}</small></span>
                <ArrowRight size={15} className="shrink-0 text-slate-300 transition group-hover:text-blue-700" />
              </Link>
            )
          })}
        </div>
      </section>
    </div>
  )
}

export default Dashboard

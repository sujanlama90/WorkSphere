
import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
    ArrowLeft,
    CalendarDays,
    Clock,
    User,
    FolderKanban,
    Flag,
    CheckCircle2,
    AlertCircle,
    RefreshCw,
    MessageSquare,
    Send,
    Paperclip,
    FileText,
    Download,
    Activity,
    ClipboardList,
    Trash2
} from 'lucide-react'

import api from '../../api/axios'

const statusOptions = [
    { value: 'TODO', label: 'To Do' },
    { value: 'IN_PROGRESS', label: 'In Progress' },
    { value: 'IN_REVIEW', label: 'In Review' },
    { value: 'COMPLETED', label: 'Completed' }
]

const statusStyles = {
    TODO: 'bg-slate-100 text-slate-700',
    IN_PROGRESS: 'bg-blue-100 text-blue-700',
    IN_REVIEW: 'bg-amber-100 text-amber-700',
    COMPLETED: 'bg-emerald-100 text-emerald-700'
}

const priorityStyles = {
    LOW: 'bg-slate-100 text-slate-600',
    MEDIUM: 'bg-blue-100 text-blue-700',
    HIGH: 'bg-orange-100 text-orange-700',
    URGENT: 'bg-red-100 text-red-700'
}

function TaskDetail() {
    const { id } = useParams()
    const navigate = useNavigate()

    const [task, setTask] = useState(null)
    const [user, setUser] = useState(null)
    const [comments, setComments] = useState([])
    const [commentText, setCommentText] = useState('')
    const [attachments, setAttachments] = useState([])
    const [activities, setActivities] = useState([])
    const [workUpdates, setWorkUpdates] = useState([])
    const [workUpdateText, setWorkUpdateText] = useState('')
    const [attachmentFile, setAttachmentFile] = useState(null)

    const [loading, setLoading] = useState(true)
    const [commentsLoading, setCommentsLoading] = useState(true)
    const [workUpdatesLoading, setWorkUpdatesLoading] = useState(true)
    const [postingWorkUpdate, setPostingWorkUpdate] = useState(false)
    const [postingComment, setPostingComment] = useState(false)
    const [uploadingAttachment, setUploadingAttachment] = useState(false)
    const [downloadingAttachment, setDownloadingAttachment] = useState(null)
    const [updating, setUpdating] = useState(false)
    const [deletingTask, setDeletingTask] = useState(false)
    const [deletingComment, setDeletingComment] = useState(null)

    const [error, setError] = useState('')
    const [commentError, setCommentError] = useState('')
    const [workUpdateError, setWorkUpdateError] = useState('')
    const [attachmentError, setAttachmentError] = useState('')
    const [success, setSuccess] = useState('')

    const fetchTask = useCallback(async () => {
        try {
            setLoading(true)
            setError('')

            const response = await api.get(`tasks/${id}/`)
            setTask(response.data)
        } catch (err) {
            setError(
                err.response?.data?.detail ||
                'Unable to load task details.'
            )
        } finally {
            setLoading(false)
        }
    }, [id])

    const fetchProfile = useCallback(async () => {
        try {
            const response = await api.get('auth/profile/')
            setUser(response.data)
            return response.data
        } catch (err) {
            console.error('Profile loading failed:', err)
            return null
        }
    }, [])

    const fetchComments = useCallback(async () => {
        try {
            setCommentsLoading(true)
            setCommentError('')

            const response = await api.get('tasks/comments/', {
                params: { task: id }
            })

            const data = response.data.results || response.data
            setComments(data)
        } catch (err) {
            setCommentError(
                err.response?.data?.detail ||
                'Unable to load comments.'
            )
        } finally {
            setCommentsLoading(false)
        }
    }, [id])

    const fetchWorkUpdates = useCallback(async () => {
        try {
            setWorkUpdatesLoading(true)
            setWorkUpdateError('')
            const response = await api.get('tasks/work-updates/', {
                params: { task: id }
            })
            setWorkUpdates(response.data.results || response.data)
        } catch (err) {
            setWorkUpdateError(
                err.response?.data?.detail ||
                'Unable to load work progress updates.'
            )
        } finally {
            setWorkUpdatesLoading(false)
        }
    }, [id])

    const fetchTaskExtras = useCallback(async (role) => {
        try {
            const activityRequest = api.get('tasks/activities/', { params: { task: id } })
            // Task attachments are intentionally unavailable to Client users
            // in the API, so do not request them or show a misleading error.
            const attachmentRequest = role === 'CLIENT'
                ? Promise.resolve(null)
                : api.get('tasks/attachments/', { params: { task: id } })
            const [attachmentResponse, activityResponse] = await Promise.all([
                attachmentRequest,
                activityRequest,
            ])
            setAttachments(
                attachmentResponse
                    ? (attachmentResponse.data.results || attachmentResponse.data)
                    : []
            )
            setActivities(activityResponse.data.results || activityResponse.data)
            setAttachmentError('')
        } catch (err) {
            setAttachmentError(
                err.response?.data?.detail ||
                'Unable to load task files and activity.'
            )
        }
    }, [id])

    useEffect(() => {
        let active = true
        Promise.resolve().then(async () => {
            if (!active) return
            fetchTask()
            fetchComments()
            fetchWorkUpdates()
            const profile = await fetchProfile()
            if (active) await fetchTaskExtras(profile?.role)
        })
        return () => { active = false }
    }, [fetchComments, fetchProfile, fetchTask, fetchTaskExtras, fetchWorkUpdates])

    const handleUploadAttachment = async (e) => {
        e.preventDefault()

        if (!attachmentFile) return

        const formData = new FormData()
        formData.append('task', id)
        formData.append('file', attachmentFile)

        try {
            setUploadingAttachment(true)
            setAttachmentError('')
            await api.post('tasks/attachments/', formData, {
                headers: { 'Content-Type': 'multipart/form-data' }
            })
            setAttachmentFile(null)
            await fetchTaskExtras()
        } catch (err) {
            setAttachmentError(
                err.response?.data?.task?.[0] ||
                err.response?.data?.detail ||
                'Unable to upload this file.'
            )
        } finally {
            setUploadingAttachment(false)
        }
    }

    const handleDownloadAttachment = async (attachment) => {
        try {
            setDownloadingAttachment(attachment.id)
            setAttachmentError('')
            const response = await api.get(`tasks/attachments/${attachment.id}/download/`, { responseType: 'blob' })
            const objectUrl = URL.createObjectURL(response.data)
            const link = document.createElement('a')
            link.href = objectUrl
            link.download = attachment.file_name || `task-attachment-${attachment.id}`
            document.body.appendChild(link)
            link.click()
            link.remove()
            URL.revokeObjectURL(objectUrl)
        } catch (err) {
            setAttachmentError(err.response?.data?.detail || 'Unable to download this attachment.')
        } finally {
            setDownloadingAttachment(null)
        }
    }
    const handlePostWorkUpdate = async (e) => {
        e.preventDefault()

        if (!workUpdateText.trim()) {
            setWorkUpdateError('Please describe the work you have completed.')
            return
        }

        try {
            setPostingWorkUpdate(true)
            setWorkUpdateError('')
            await api.post('tasks/work-updates/', {
                task: Number(id),
                description: workUpdateText.trim()
            })
            setWorkUpdateText('')
            setSuccess('Work progress update posted successfully!')
            await fetchWorkUpdates()
        } catch (err) {
            const errorData = err.response?.data
            setWorkUpdateError(
                errorData?.description?.[0] ||
                errorData?.task?.[0] ||
                errorData?.detail ||
                'Unable to post work progress update.'
            )
        } finally {
            setPostingWorkUpdate(false)
        }
    }

    const handlePostComment = async (e) => {
        e.preventDefault()

        if (!commentText.trim()) {
            setCommentError('Please enter a comment.')
            return
        }

        try {
            setPostingComment(true)
            setCommentError('')
            setSuccess('')

            await api.post('tasks/comments/', {
                task: Number(id),
                message: commentText.trim()
            })

            setCommentText('')
            setSuccess('Comment posted successfully!')

            await fetchComments()
        } catch (err) {
            const errorData = err.response?.data

            setCommentError(
                errorData?.message?.[0] ||
                errorData?.task?.[0] ||
                errorData?.detail ||
                'Unable to post comment.'
            )
        } finally {
            setPostingComment(false)
        }
    }

    const handleDeleteComment = async (comment) => {
        const canDelete = user && (
            user.role === 'ADMIN' ||
            user.role === 'PROJECT_MANAGER' ||
            comment.user_id === user.id
        )
        if (!canDelete) return

        const confirmed = window.confirm('Are you sure you want to delete this comment?')
        if (!confirmed) return

        try {
            setDeletingComment(comment.id)
            setCommentError('')
            setSuccess('')
            await api.delete(`tasks/comments/${comment.id}/`)
            setComments(current => current.filter(item => item.id !== comment.id))
            setSuccess('Comment deleted successfully!')
        } catch (err) {
            setCommentError(
                err.response?.data?.detail ||
                'Unable to delete this comment.'
            )
        } finally {
            setDeletingComment(null)
        }
    }

    const handleStatusUpdate = async (newStatus) => {
        if (!newStatus || newStatus === task.status) return

        try {
            setUpdating(true)
            setError('')
            setSuccess('')

            const response = await api.patch(`tasks/${id}/`, {
                status: newStatus
            })

            setTask(response.data)
            setSuccess('Task status updated successfully!')
        } catch (err) {
            const errorData = err.response?.data

            setError(
                errorData?.status?.[0] ||
                errorData?.detail ||
                'Unable to update task status.'
            )
        } finally {
            setUpdating(false)
        }
    }

    const handleDeleteTask = async () => {
        if (!task || !user || !['ADMIN', 'PROJECT_MANAGER'].includes(user.role) || task.status !== 'TODO') return

        const confirmed = window.confirm(
            `Delete TODO task "${task.title}"? Its comments, attachments and activity records will also be removed. Tasks with time-tracking records cannot be deleted.`
        )
        if (!confirmed) return

        try {
            setDeletingTask(true)
            setError('')
            await api.delete(`tasks/${id}/`)
            navigate('/workspace/tasks', { replace: true })
        } catch (err) {
            setError(
                err.response?.data?.detail ||
                'Unable to delete this task.'
            )
        } finally {
            setDeletingTask(false)
        }
    }

    const getAllowedStatuses = () => {
        if (!task || !user) return []

        if (user.role === 'EMPLOYEE') {
            if (task.status === 'TODO') return ['IN_PROGRESS']
            if (task.status === 'IN_PROGRESS') return ['IN_REVIEW']
            return []
        }

        if (user.role === 'PROJECT_MANAGER') {
            if (task.status === 'IN_REVIEW') {
                return ['COMPLETED', 'IN_PROGRESS']
            }
            return []
        }

        if (user.role === 'ADMIN') {
            return statusOptions
                .filter(item => item.value !== task.status)
                .map(item => item.value)
        }

        return []
    }

    const formatDate = (date) => {
        if (!date) return 'Not available'

        return new Date(date).toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'long',
            day: 'numeric'
        })
    }

    const formatDateTime = (date) => {
        if (!date) return ''

        return new Date(date).toLocaleString('en-US', {
            dateStyle: 'medium',
            timeStyle: 'short'
        })
    }

    if (loading) {
        return (
            <div className="flex min-h-[40vh] items-center justify-center">
                <RefreshCw className="animate-spin text-indigo-600" size={32} />
            </div>
        )
    }

    if (error && !task) {
        return (
            <div className="flex min-h-[40vh] flex-col items-center justify-center p-6">
                <AlertCircle size={40} className="text-red-500 mb-4" />
                <p className="text-slate-700 mb-4">{error}</p>
                <button
                    onClick={() => navigate(-1)}
                    className="px-5 py-2 bg-indigo-600 text-white rounded-lg"
                >
                    Go Back
                </button>
            </div>
        )
    }

    if (!task) return null

    const allowedStatuses = getAllowedStatuses()

    return (
        <div className="mx-auto max-w-5xl space-y-6">
            <div className="space-y-6">

                <button
                    onClick={() => navigate(-1)}
                    className="flex items-center gap-2 text-slate-600 hover:text-indigo-600 mb-6"
                >
                    <ArrowLeft size={18} />
                    Back
                </button>

                {/* Task Details */}
                <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">

                    <div className="p-6 md:p-8 border-b border-slate-100">
                        <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">

                            <div>
                                <p className="text-sm font-semibold text-indigo-600 mb-2">
                                    TASK #{task.id}
                                </p>

                                <h1 className="text-2xl md:text-3xl font-bold text-slate-900">
                                    {task.title}
                                </h1>

                                <p className="text-slate-500 mt-3">
                                    {task.project_name || `Project #${task.project}`}
                                </p>
                            </div>

                            <div className="flex flex-wrap items-center gap-2">
                                <span className={`px-3 py-1.5 rounded-full text-xs font-semibold ${statusStyles[task.status] || ''}`}>
                                    {task.status?.replace('_', ' ')}
                                </span>

                                <span className={`px-3 py-1.5 rounded-full text-xs font-semibold ${priorityStyles[task.priority] || ''}`}>
                                    {task.priority}
                                </span>

                                {user && ['ADMIN', 'PROJECT_MANAGER'].includes(user.role) && task.status === 'TODO' && (
                                    <button
                                        type="button"
                                        onClick={handleDeleteTask}
                                        disabled={deletingTask}
                                        className="inline-flex items-center gap-2 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                                    >
                                        <Trash2 size={14} />
                                        {deletingTask ? 'Deleting...' : 'Delete task'}
                                    </button>
                                )}
                            </div>
                        </div>
                    </div>

                    <div className="p-6 md:p-8">

                        {error && (
                            <div className="mb-5 p-4 rounded-lg bg-red-50 text-red-700 text-sm">
                                {error}
                            </div>
                        )}

                        {success && (
                            <div className="mb-5 p-4 rounded-lg bg-emerald-50 text-emerald-700 text-sm flex items-center gap-2">
                                <CheckCircle2 size={18} />
                                {success}
                            </div>
                        )}

                        <h2 className="text-lg font-bold text-slate-900 mb-3">
                            Description
                        </h2>

                        <p className="text-slate-600 leading-7 whitespace-pre-wrap">
                            {task.description || 'No description provided.'}
                        </p>

                        <div className="grid sm:grid-cols-2 gap-5 mt-8">

                            <InfoItem icon={FolderKanban} label="Project" value={task.project_name || `Project #${task.project}`} />

                            <InfoItem
                                icon={User}
                                label="Assigned Employee"
                                value={task.assigned_to_name || (task.assigned_to ? `User #${task.assigned_to}` : 'Unassigned')}
                            />

                            <InfoItem icon={Flag} label="Priority" value={task.priority} />

                            <InfoItem icon={CalendarDays} label="Due Date" value={formatDate(task.due_date)} />

                            <InfoItem icon={Clock} label="Created At" value={formatDate(task.created_at)} />

                            <InfoItem icon={RefreshCw} label="Last Updated" value={formatDate(task.updated_at)} />

                        </div>

                        {/* Status Update */}
                        {allowedStatuses.length > 0 && (
                            <div className="mt-10 pt-7 border-t border-slate-100">

                                <h2 className="text-lg font-bold text-slate-900 mb-2">
                                    Update Task Status
                                </h2>

                                <p className="text-sm text-slate-500 mb-4">
                                    Current status: {task.status.replace('_', ' ')}
                                </p>

                                <div className="flex flex-wrap gap-3">
                                    {allowedStatuses.map(status => (
                                        <button
                                            key={status}
                                            disabled={updating}
                                            onClick={() => handleStatusUpdate(status)}
                                            className="px-5 py-3 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 disabled:opacity-50 transition"
                                        >
                                            {updating
                                                ? 'Updating...'
                                                : statusOptions.find(item => item.value === status)?.label}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        )}
                    </div>
                </div>

                <section className="mt-8 grid gap-6 lg:grid-cols-2">
                    {user && user.role !== 'CLIENT' && (
                    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                        <div className="flex items-center gap-3">
                            <span className="rounded-xl bg-blue-50 p-3 text-blue-700"><Paperclip size={20} /></span>
                            <div>
                                <h2 className="font-bold text-slate-900">Attachments</h2>
                                <p className="text-xs text-slate-500">{attachments.length} file(s)</p>
                            </div>
                        </div>
                        {attachmentError && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{attachmentError}</p>}
                        <div className="mt-4 space-y-2">
                            {attachments.map(attachment => (
                                <button type="button" key={attachment.id} onClick={() => handleDownloadAttachment(attachment)} disabled={downloadingAttachment === attachment.id} className="flex w-full items-center gap-3 rounded-xl border border-slate-100 p-3 text-left text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50">
                                    <FileText size={17} className="shrink-0 text-blue-600" />
                                    <span className="min-w-0 flex-1 truncate">{attachment.file_name || `Attachment #${attachment.id}`}</span>
                                    <span className="inline-flex items-center gap-1 text-xs text-slate-400"><Download size={13} />{downloadingAttachment === attachment.id ? 'Preparing…' : 'Download'}</span>
                                </button>
                            ))}
                            {attachments.length === 0 && !attachmentError && <p className="py-3 text-sm text-slate-400">No files have been added to this task.</p>}
                        </div>
                        <form onSubmit={handleUploadAttachment} className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
                            <input type="file" onChange={event => setAttachmentFile(event.target.files?.[0] || null)} className="min-w-0 flex-1 text-xs" />
                            <button disabled={!attachmentFile || uploadingAttachment} className="rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50">
                                {uploadingAttachment ? 'Uploading...' : 'Upload file'}
                            </button>
                        </form>
                    </div>
                    )}

                    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                        <div className="flex items-center gap-3">
                            <span className="rounded-xl bg-violet-50 p-3 text-violet-700"><Activity size={20} /></span>
                            <div>
                                <h2 className="font-bold text-slate-900">Task activity</h2>
                                <p className="text-xs text-slate-500">A history of updates and changes.</p>
                            </div>
                        </div>
                        <div className="mt-5 max-h-72 space-y-4 overflow-y-auto">
                            {activities.map(activity => (
                                <div key={activity.id} className="flex gap-3">
                                    <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-violet-500" />
                                    <div>
                                        <p className="text-sm font-medium text-slate-700">{activity.description}</p>
                                        <p className="mt-1 text-xs text-slate-400">{activity.user} · {formatDateTime(activity.created_at)}</p>
                                    </div>
                                </div>
                            ))}
                            {activities.length === 0 && <p className="text-sm text-slate-400">No activity recorded yet.</p>}
                        </div>
                    </div>
                </section>

                {/* Work Progress Updates */}
                <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm md:p-8">
                    <div className="mb-6 flex items-center gap-3">
                        <div className="rounded-xl bg-indigo-50 p-3 text-indigo-600">
                            <ClipboardList size={22} />
                        </div>
                        <div>
                            <h2 className="text-xl font-bold text-slate-900">Work Progress Updates</h2>
                            <p className="text-sm text-slate-500">
                                A running record of the work completed on this task.
                            </p>
                        </div>
                    </div>

                    {user?.role === 'EMPLOYEE' &&
                        task.assigned_to === user.id &&
                        task.status === 'IN_PROGRESS' && (
                        <form onSubmit={handlePostWorkUpdate} className="mb-7">
                            <label className="mb-2 block text-sm font-semibold text-slate-700">
                                What work have you done?
                            </label>
                            <textarea
                                value={workUpdateText}
                                onChange={(event) => setWorkUpdateText(event.target.value)}
                                rows={3}
                                maxLength={5000}
                                placeholder="Describe the work you have completed or what you are currently working on..."
                                className="w-full resize-y rounded-xl border border-slate-200 p-4 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500"
                            />
                            {workUpdateError && (
                                <p className="mt-2 rounded-lg bg-red-50 p-3 text-sm text-red-700">
                                    {workUpdateError}
                                </p>
                            )}
                            <div className="mt-3 flex justify-end">
                                <button
                                    type="submit"
                                    disabled={postingWorkUpdate || !workUpdateText.trim()}
                                    className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                                >
                                    {postingWorkUpdate ? (
                                        <>
                                            <RefreshCw size={17} className="animate-spin" />
                                            Posting...
                                        </>
                                    ) : (
                                        <>
                                            <Send size={17} />
                                            Post Update
                                        </>
                                    )}
                                </button>
                            </div>
                        </form>
                    )}

                    {user?.role === 'EMPLOYEE' && task.status !== 'IN_PROGRESS' && (
                        <p className="mb-6 rounded-lg bg-slate-50 p-3 text-sm text-slate-500">
                            Work updates can be posted while the task is in progress. Posting is closed while the task is awaiting review or completed.
                        </p>
                    )}

                    <div className="border-t border-slate-100 pt-6">
                        <h3 className="mb-5 font-bold text-slate-900">
                            Previous Updates ({workUpdates.length})
                        </h3>

                        {workUpdatesLoading ? (
                            <div className="flex justify-center py-8">
                                <RefreshCw className="animate-spin text-indigo-600" />
                            </div>
                        ) : workUpdateError && workUpdates.length === 0 ? (
                            <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{workUpdateError}</p>
                        ) : workUpdates.length === 0 ? (
                            <div className="py-8 text-center">
                                <ClipboardList size={34} className="mx-auto mb-3 text-slate-300" />
                                <p className="font-medium text-slate-500">No work updates yet.</p>
                                <p className="mt-1 text-sm text-slate-400">Employee updates will appear here.</p>
                            </div>
                        ) : (
                            <div className="space-y-4">
                                {workUpdates.map(update => (
                                    <article key={update.id} className="rounded-xl border border-slate-100 bg-slate-50 p-4">
                                        <div className="mb-2 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
                                            <p className="text-sm font-bold text-slate-800">{update.employee}</p>
                                            <p className="text-xs text-slate-400">{formatDateTime(update.created_at)}</p>
                                        </div>
                                        <p className="whitespace-pre-wrap text-sm leading-6 text-slate-700">{update.description}</p>
                                    </article>
                                ))}
                            </div>
                        )}
                    </div>
                </section>

                {/* Comments Section */}
                <div className="mt-8 bg-white rounded-2xl border border-slate-200 shadow-sm p-6 md:p-8">

                    <div className="flex items-center gap-3 mb-6">
                        <div className="p-3 bg-indigo-50 text-indigo-600 rounded-xl">
                            <MessageSquare size={22} />
                        </div>

                        <div>
                            <h2 className="text-xl font-bold text-slate-900">
                                Comments
                            </h2>
                            <p className="text-sm text-slate-500">
                                Discuss and share feedback about this task.
                            </p>
                        </div>
                    </div>

                    {/* Add Comment */}
                    <form onSubmit={handlePostComment} className="mb-8">

                        <label className="block text-sm font-semibold text-slate-700 mb-2">
                            Write a comment
                        </label>

                        <textarea
                            value={commentText}
                            onChange={(e) => setCommentText(e.target.value)}
                            rows={3}
                            placeholder="Write your feedback or message..."
                            className="w-full border border-slate-200 rounded-xl p-4 text-sm outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 resize-y"
                        />

                        {commentError && (
                            <p className="text-sm text-red-600 mt-2">
                                {commentError}
                            </p>
                        )}

                        <div className="flex justify-end mt-3">
                            <button
                                type="submit"
                                disabled={postingComment || !commentText.trim()}
                                className="flex items-center gap-2 px-5 py-3 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 disabled:opacity-50 transition"
                            >
                                {postingComment ? (
                                    <>
                                        <RefreshCw size={17} className="animate-spin" />
                                        Posting...
                                    </>
                                ) : (
                                    <>
                                        <Send size={17} />
                                        Post Comment
                                    </>
                                )}
                            </button>
                        </div>
                    </form>

                    <div className="border-t border-slate-100 pt-6">

                        <h3 className="font-bold text-slate-900 mb-5">
                            All Comments ({comments.length})
                        </h3>

                        {commentsLoading ? (
                            <div className="flex justify-center py-8">
                                <RefreshCw className="animate-spin text-indigo-600" />
                            </div>
                        ) : comments.length === 0 ? (
                            <div className="text-center py-10">
                                <MessageSquare size={35} className="mx-auto text-slate-300 mb-3" />
                                <p className="text-slate-500 font-medium">
                                    No comments yet.
                                </p>
                                <p className="text-sm text-slate-400 mt-1">
                                    Be the first to share your feedback.
                                </p>
                            </div>
                        ) : (
                            <div className="space-y-4">
                                {comments.map(comment => (
                                    <div
                                        key={comment.id}
                                        className="p-4 rounded-xl bg-slate-50 border border-slate-100"
                                    >
                                        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-3">

                                            <div className="flex items-center gap-2">
                                                {comment.user_profile_picture_url ? (
                                                    <img src={comment.user_profile_picture_url} alt="" className="h-9 w-9 rounded-full object-cover ring-2 ring-white" />
                                                ) : (
                                                    <div className="w-9 h-9 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold">
                                                        {comment.user?.charAt(0)?.toUpperCase() || 'U'}
                                                    </div>
                                                )}

                                                <div>
                                                    <p className="text-sm font-bold text-slate-800">
                                                        {comment.user}
                                                    </p>
                                                    <p className="text-xs text-slate-400">
                                                        {formatDateTime(comment.created_at)}
                                                    </p>
                                                </div>
                                            </div>

                                            {user && (
                                                user.role === 'ADMIN' ||
                                                user.role === 'PROJECT_MANAGER' ||
                                                comment.user_id === user.id
                                            ) && (
                                                <button
                                                    type="button"
                                                    onClick={() => handleDeleteComment(comment)}
                                                    disabled={deletingComment === comment.id}
                                                    className="inline-flex items-center gap-1 self-start rounded-lg px-2.5 py-1.5 text-xs font-semibold text-red-600 transition hover:bg-red-50 disabled:opacity-50"
                                                >
                                                    <Trash2 size={14} />
                                                    {deletingComment === comment.id ? 'Deleting...' : 'Delete'}
                                                </button>
                                            )}

                                        </div>

                                        <p className="text-sm text-slate-700 leading-6 whitespace-pre-wrap">
                                            {comment.message}
                                        </p>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                </div>

            </div>
        </div>
    )
}

function InfoItem({ icon: Icon, label, value }) {
    return (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-slate-50">
            <div className="p-2 rounded-lg bg-white text-indigo-600">
                <Icon size={19} />
            </div>

            <div>
                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
                    {label}
                </p>
                <p className="text-sm font-semibold text-slate-800 mt-1">
                    {value}
                </p>
            </div>
        </div>
    )
}

export default TaskDetail

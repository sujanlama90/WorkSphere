import { Link, useSearchParams } from 'react-router-dom'
import {
  ArrowLeft,
  CheckCircle2,
  Clock3,
  ShieldCheck,
  XCircle,
} from 'lucide-react'

const money = (value) => {
  if (value === null || value === undefined || value === '') return '—'
  return new Intl.NumberFormat('en-NP', {
    style: 'currency',
    currency: 'NPR',
    maximumFractionDigits: 2,
  }).format(Number(value))
}

function PaymentResult() {
  const [params] = useSearchParams()
  const result = params.get('result') || 'pending'
  const message = params.get('message')
  const project = params.get('project')
  const amount = params.get('amount')
  const paymentType = params.get('payment_type')
  const paymentId = params.get('payment_id')
  const paymentStatus = params.get('payment_status')

  const isSuccess = result === 'success'
  const isFailure = result === 'failure'

  const view = isSuccess
    ? {
        Icon: CheckCircle2,
        iconWrap: 'bg-emerald-100 text-emerald-600',
        accent: 'text-emerald-700',
        eyebrow: 'Payment confirmed',
        title: 'Payment successful!',
        description: 'Your payment has been verified securely by WorkSphere.',
        status: 'PAID',
        statusStyle: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
      }
    : isFailure
      ? {
          Icon: XCircle,
          iconWrap: 'bg-rose-100 text-rose-600',
          accent: 'text-rose-700',
          eyebrow: 'Payment not completed',
          title: 'Payment unsuccessful',
          description: 'We could not confirm this payment.',
          status: 'NOT CONFIRMED',
          statusStyle: 'bg-rose-50 text-rose-700 ring-rose-200',
        }
      : {
          Icon: Clock3,
          iconWrap: 'bg-amber-100 text-amber-600',
          accent: 'text-amber-700',
          eyebrow: 'Confirmation pending',
          title: 'Your payment is being checked',
          description: 'The gateway has not returned a final verified result yet.',
          status: paymentStatus || 'PENDING',
          statusStyle: 'bg-amber-50 text-amber-700 ring-amber-200',
        }

  const { Icon } = view

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-slate-50 px-4 py-12">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-72 bg-gradient-to-b from-blue-100/70 to-transparent" />

      <div className="relative w-full max-w-xl">
        <div className="mb-7 flex items-center justify-center gap-2">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-lg font-black text-white shadow-lg shadow-blue-600/20">W</span>
          <span className="text-lg font-extrabold tracking-tight text-slate-900">WorkSphere</span>
        </div>

        <section className="overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-xl shadow-slate-200/70">
          <div className="px-6 pb-8 pt-10 text-center sm:px-10">
            <div className={`mx-auto flex h-24 w-24 items-center justify-center rounded-full ${view.iconWrap}`}>
              <Icon size={48} strokeWidth={1.7} />
            </div>
            <p className={`mt-6 text-[11px] font-extrabold uppercase tracking-[0.22em] ${view.accent}`}>{view.eyebrow}</p>
            <h1 className="mt-3 text-3xl font-black tracking-tight text-slate-950 sm:text-4xl">{view.title}</h1>
            <p className="mx-auto mt-3 max-w-md text-sm leading-6 text-slate-500">{message || view.description}</p>
          </div>

          <div className="mx-6 rounded-2xl border border-slate-100 bg-slate-50 p-5 sm:mx-8">
            <div className="flex items-center justify-between gap-3 border-b border-slate-200 pb-4">
              <span className="text-xs font-semibold text-slate-500">Transaction details</span>
              <span className={`rounded-full px-3 py-1.5 text-[10px] font-extrabold tracking-wider ring-1 ring-inset ${view.statusStyle}`}>{view.status}</span>
            </div>

            <dl className="mt-4 grid grid-cols-2 gap-x-5 gap-y-5">
              <div className="col-span-2">
                <dt className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Project</dt>
                <dd className="mt-1 text-sm font-bold text-slate-800">{project || 'Project payment'}</dd>
              </div>
              <div>
                <dt className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Amount</dt>
                <dd className="mt-1 text-lg font-extrabold text-slate-950">{money(amount)}</dd>
              </div>
              <div>
                <dt className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Payment type</dt>
                <dd className="mt-1 text-sm font-bold text-slate-800">{paymentType || '—'}</dd>
              </div>
              <div className="col-span-2">
                <dt className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Payment reference</dt>
                <dd className="mt-1 break-all font-mono text-xs text-slate-600">{paymentId ? `#${paymentId}` : 'Not available'}</dd>
              </div>
            </dl>
          </div>

          <div className="px-6 pb-8 pt-6 sm:px-8">
            <div className="mb-6 flex items-start gap-3 rounded-xl border border-blue-100 bg-blue-50 px-4 py-3.5 text-xs leading-5 text-blue-800">
              <ShieldCheck size={17} className="mt-0.5 shrink-0" />
              <p>
                {isSuccess
                  ? 'Your transaction was verified by the WorkSphere server. Thank you for choosing WorkSphere.'
                  : isFailure
                    ? 'If money was deducted from your account, please contact support before attempting another payment.'
                    : 'Please do not start another payment while this transaction is awaiting confirmation.'}
              </p>
            </div>

            <Link
              to="/workspace/payments"
              className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-bold text-white shadow-lg shadow-blue-600/20 transition hover:bg-blue-700 focus:outline-none focus:ring-4 focus:ring-blue-100"
            >
              <ArrowLeft size={17} /> Back to Payment Center
            </Link>
          </div>
        </section>

        <p className="mt-6 text-center text-[11px] font-medium text-slate-400">Secure payment processing · WorkSphere</p>
      </div>
    </main>
  )
}

export default PaymentResult

import { Link, useSearchParams } from 'react-router-dom'
import { CheckCircle2, XCircle, Clock3, ArrowLeft, LayoutDashboard, ShieldCheck } from 'lucide-react'

const money = (value) => {
  if (!value) return '—'
  return new Intl.NumberFormat('en-NP', {
    style: 'currency',
    currency: 'NPR',
    maximumFractionDigits: 2,
  }).format(Number(value))
}

function PaymentResult() {
  const [params] = useSearchParams()
  const result = params.get('result') || 'pending'
  const message = params.get('message') || 'Your payment status is being checked.'
  const isSuccess = result === 'success'
  const isFailure = result === 'failure'
  const project = params.get('project')
  const amount = params.get('amount')
  const paymentType = params.get('payment_type')
  const paymentId = params.get('payment_id')
  const paymentStatus = params.get('payment_status')

  const theme = isSuccess
    ? {
        Icon: CheckCircle2,
        iconStyle: 'bg-emerald-100 text-emerald-600',
        eyebrow: 'Payment successful',
        title: 'Thank you for your payment!',
        description: 'Your transaction has been verified securely by WorkSphere.',
        statusStyle: 'bg-emerald-50 text-emerald-700',
        statusText: 'PAID',
      }
    : isFailure
      ? {
          Icon: XCircle,
          iconStyle: 'bg-rose-100 text-rose-600',
          eyebrow: 'Payment unsuccessful',
          title: 'We could not complete your payment',
          description: 'No successful payment has been recorded for this attempt.',
          statusStyle: 'bg-rose-50 text-rose-700',
          statusText: 'NOT CONFIRMED',
        }
      : {
          Icon: Clock3,
          iconStyle: 'bg-amber-100 text-amber-600',
          eyebrow: 'Payment awaiting confirmation',
          title: 'Your payment is not confirmed yet',
          description: 'Please check the transaction status from Payment Center before trying another payment.',
          statusStyle: 'bg-amber-50 text-amber-700',
          statusText: paymentStatus || 'PENDING',
        }

  const { Icon } = theme

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-xl">
        <div className="mb-6 flex items-center justify-center gap-2 text-sm font-extrabold tracking-tight text-slate-900">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white">W</span>
          WorkSphere
        </div>

        <section className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl shadow-slate-200/60">
          <div className="px-6 pb-7 pt-10 text-center sm:px-10">
            <div className={`mx-auto flex h-20 w-20 items-center justify-center rounded-full ${theme.iconStyle}`}>
              <Icon size={42} strokeWidth={1.8} />
            </div>
            <p className="mt-6 text-[11px] font-extrabold uppercase tracking-[0.2em] text-slate-400">{theme.eyebrow}</p>
            <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-950 sm:text-3xl">{theme.title}</h1>
            <p className="mx-auto mt-3 max-w-md text-sm leading-6 text-slate-500">{message || theme.description}</p>
          </div>

          <div className="mx-6 rounded-2xl border border-slate-100 bg-slate-50 p-5 sm:mx-8">
            <div className="flex items-center justify-between gap-3 border-b border-slate-200 pb-4">
              <span className="text-xs font-semibold text-slate-500">Transaction status</span>
              <span className={`rounded-full px-3 py-1.5 text-[10px] font-extrabold tracking-wider ${theme.statusStyle}`}>{theme.statusText}</span>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-x-4 gap-y-5">
              <div className="col-span-2">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Project</p>
                <p className="mt-1 text-sm font-bold text-slate-800">{project || 'Project payment'}</p>
              </div>
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Amount</p>
                <p className="mt-1 text-lg font-extrabold text-slate-900">{money(amount)}</p>
              </div>
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Payment type</p>
                <p className="mt-1 text-sm font-bold text-slate-800">{paymentType || '—'}</p>
              </div>
              <div className="col-span-2">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Payment reference</p>
                <p className="mt-1 break-all font-mono text-xs text-slate-600">{paymentId ? `#${paymentId}` : 'Not available'}</p>
              </div>
            </div>
          </div>

          <div className="px-6 py-7 sm:px-8">
            <div className="mb-5 flex items-start gap-2 rounded-xl bg-blue-50 px-4 py-3 text-xs leading-5 text-blue-800">
              <ShieldCheck size={16} className="mt-0.5 shrink-0" />
              <p>{isSuccess ? 'Your payment has been verified by the WorkSphere server. You can review the updated balance in Payment Center.' : isFailure ? 'If money was deducted, do not pay again immediately. Return to Payment Center and check the transaction status first.' : 'The transaction may still be processing. Return to Payment Center and use Check payment status before starting another payment.'}</p>
            </div>

            <Link to="/workspace/payments" className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-bold text-white shadow-lg shadow-blue-600/20 transition hover:bg-blue-700">
              <ArrowLeft size={16} /> Back to Payment Center
            </Link>
            <Link to="/dashboard" className="mt-3 flex h-11 w-full items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-sm font-bold text-slate-600 transition hover:bg-slate-50">
              <LayoutDashboard size={16} /> Go to Dashboard
            </Link>
          </div>
        </section>
        <p className="mt-5 text-center text-[11px] text-slate-400">Secure payment processing · WorkSphere</p>
      </div>
    </main>
  )
}

export default PaymentResult

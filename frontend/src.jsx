import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { useId, useRef } from 'react'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom'
import './styles.css'

const steps = [
  ['REQUEST_SUBMITTED', 'Request submitted'],
  ['PROCUREMENT_REVIEW', 'Procurement review'],
  ['PO_PREPARATION', 'PO preparation'],
  ['PO_APPROVAL', 'PO approval'],
  ['AWAITING_INVOICE', 'Awaiting invoice'],
  ['INVOICE_PROCESSING', 'Invoice processing'],
  ['EXCEPTION_REVIEW', 'Exception review'],
  ['PAYMENT_READY', 'Payment ready'],
]
const labels = Object.fromEntries(steps)
const creators = ['FINANCE_EMPLOYEE', 'PROCUREMENT_EMPLOYEE', 'MANAGER']
const tokenKey = 'zyvex-access-token'
const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })
const time = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

async function api(path, body, signal, asPdf = false) {
  const token = sessionStorage.getItem(tokenKey)
  const multipart = body instanceof FormData
  const headers = body && !multipart ? { 'Content-Type': 'application/json' } : {}
  if (token) headers.Authorization = 'Bearer ' + token
  const response = await fetch((import.meta.env.VITE_API_BASE_URL || '/api/v1') + path, {
    headers, signal, method: body ? 'POST' : 'GET', body: multipart ? body : body ? JSON.stringify(body) : undefined,
  })
  if (response.ok) return asPdf ? response.blob() : response.json()
  const data = await response.json()
  if (response.status === 401 && path !== '/auth/login') {
    sessionStorage.removeItem(tokenKey)
    window.dispatchEvent(new Event('zyvex-session-expired'))
  }
  throw new Error(data.detail?.message || 'Please check the fields and try again.')
}

function useResource(path, revision = 0) {
  const [result, setResult] = useState({})
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    api(path, undefined, controller.signal)
      .then(data => setResult({ path, revision, data }))
      .catch(error => {
        if (!controller.signal.aborted) setResult({ path, revision, error: error.message })
      })
    return () => controller.abort()
  }, [path, revision])
  return result.path === path && result.revision === revision ? result : {}
}

function ErrorMessage({ message }) {
  return message && <p className="error" role="alert">{message}</p>
}

function Login({ onLogin }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const result = await api('/auth/login', Object.fromEntries(data))
      sessionStorage.setItem(tokenKey, result.access_token)
      onLogin(result.user)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }
  return <main className="login card">
    <span className="brand">ZYVEX</span>
    <h1>Sign in</h1>
    <form onSubmit={submit}>
      <label>Email<input type="email" name="email" autoComplete="username" required /></label>
      <label>Password<input type="password" name="password" autoComplete="current-password" required /></label>
      <ErrorMessage message={error} />
      <button disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      <fieldset className="demo-accounts">
        <legend>Demo accounts</legend>
        {['Finance', 'Procurement', 'Manager'].map(role =>
          <button key={role} type="button" className="secondary" disabled={busy} onClick={event => {
            const { email, password } = event.currentTarget.form.elements
            email.value = role.toLowerCase() + '@zyvex.demo'
            password.value = 'ZyvexDemo!2026'
            setError('')
            password.focus()
          }}>{role}</button>)}
      </fieldset>
    </form>
  </main>
}

function RequestList({ user }) {
  const { data, error } = useResource('/requests')
  const [needsAction, setNeedsAction] = useState(false)
  const actionRequests = data?.filter(request => request.needs_your_action)
  const requests = needsAction ? actionRequests : data
  return <main>
    <div className="heading">
      <h1>Purchase requests</h1>
      {creators.includes(user.role) && <Link className="button" to="/requests/new">New request</Link>}
    </div>
    <div className="request-views" role="group" aria-label="Request view">
      <button type="button" aria-pressed={!needsAction} onClick={() => setNeedsAction(false)}>All requests</button>
      <button type="button" aria-pressed={needsAction} onClick={() => setNeedsAction(true)}>Needs your action
        {actionRequests && <span className="request-count">{actionRequests.length}</span>}
      </button>
    </div>
    <section className="card table-card request-table" tabIndex={requests?.length ? 0 : undefined}
      aria-label={needsAction ? 'Needs your action' : 'All requests'}>
      <ErrorMessage message={error} />
      {!data && !error && <p>Loading requests…</p>}
      {requests?.length === 0 && <p>{needsAction ? 'No requests need your action.' : 'No purchase requests yet.'}</p>}
      {requests?.length > 0 && <table>
        <thead><tr><th>Request</th><th>Passport ID</th><th>Current step</th>
          <th>{needsAction ? 'Why it needs your action' : 'Waiting on'}</th></tr></thead>
        <tbody>{requests.map(request => <tr key={request.passport_no}>
          <td><strong>{request.title}</strong><small>{request.request_no} · {request.requester}</small></td>
          <td><Link className="passport-link" to={'/passports/' + request.passport_no}>{request.passport_no}</Link></td>
          <td><span className={stageClass(request.current_step)}>{labels[request.current_step]}</span></td>
          <td>{request.waiting_on_department || 'None'}{needsAction && <small>{request.waiting_reason}</small>}</td>
        </tr>)}</tbody>
      </table>}
    </section>
    <RecentInvoices />
  </main>
}

function RecentInvoices() {
  const { data, error } = useResource('/invoices')
  const [selected, setSelected] = useState(null)
  const detailed = Boolean(data?.[0]?.fields)
  return <section className="card procurement" aria-labelledby="recent-invoices">
    <h2 id="recent-invoices">Recent invoices</h2>
    <ErrorMessage message={error} />
    {!data && !error && <p>Loading invoices…</p>}
    {data?.length === 0 && <p>No invoices uploaded yet.</p>}
    {data?.length > 0 && <div className="table-card" tabIndex={0} role="region" aria-label="Recent invoice records">
      <table>
        <thead><tr>
          {detailed && <>
            <th scope="col">Invoice number</th><th scope="col">Supplier</th><th scope="col">PO reference</th>
            <th scope="col" className="money">Total</th>
          </>}
          <th scope="col">Status</th><th scope="col">Actions</th>
        </tr></thead>
        <tbody>{data.map(invoice => <tr key={invoice.id}>
          {invoice.fields && <>
            <th scope="row">{invoice.fields.invoice_number}</th><td>{invoice.fields.supplier}</td>
            <td>{invoice.fields.po_reference}</td><td className="money">{formatPaise(invoice.fields.total_minor)}</td>
          </>}
          <td><InvoiceStatus status={invoice.status} /></td>
          <td><div className="invoice-list-actions">
            <Link to={`/passports/${invoice.passport_no}#invoice-${invoice.id}`}>Open Passport
              <span className="invoice-passport">{invoice.passport_no}</span>
            </Link>
            {invoice.fields && <button type="button" className="secondary" onClick={() => setSelected(invoice)}>View PDF</button>}
          </div></td>
        </tr>)}</tbody>
      </table>
    </div>}
    {selected && <InvoicePdf invoice={selected} onClose={() => setSelected(null)} />}
  </section>
}

function InvoicePdf({ invoice, onClose }) {
  const dialog = useRef(null)
  const titleId = useId()
  const [url, setUrl] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    let objectUrl
    dialog.current.showModal()
    api(`/passports/${invoice.passport_no}/invoices/${invoice.id}/pdf`, undefined, controller.signal, true)
      .then(blob => {
        if (controller.signal.aborted) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch(failure => { if (!controller.signal.aborted) setError(failure.message) })
    return () => {
      controller.abort()
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [invoice])
  return <dialog ref={dialog} className="card invoice-pdf" aria-labelledby={titleId} onClose={onClose}>
    <div className="heading">
      <h2 id={titleId}>Invoice {invoice.fields.invoice_number}</h2>
      <form method="dialog"><button className="secondary">Close PDF</button></form>
    </div>
    <ErrorMessage message={error} />
    {!url && !error && <p role="status">Loading PDF…</p>}
    {url && <iframe title={`PDF for invoice ${invoice.fields.invoice_number}`} src={url} />}
  </dialog>
}

function NewRequest({ user }) {
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [priceError, setPriceError] = useState(false)
  if (!creators.includes(user.role)) return <Navigate to="/requests" replace />
  async function submit(event) {
    event.preventDefault()
    if (busy) return
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    const price = fields.price === '' ? null : parsePaise(fields.price)
    if (price > maxUnitPricePaise) {
      setPriceError(true)
      return
    }
    setBusy(true)
    setError('')
    try {
      const request = await api('/requests', {
        title: fields.title, justification: fields.justification, priority: fields.priority,
        needed_by: fields.needed_by || null,
        item: { description: fields.description, quantity: Number(fields.quantity), estimated_unit_price_minor: price },
      })
      navigate('/passports/' + request.passport_no, { replace: true })
    } catch (failure) {
      setError(failure.message)
      setBusy(false)
    }
  }
  return <main className="narrow">
    <Link to="/requests">Purchase requests</Link>
    <h1>New purchase request</h1>
    <form className="card" onSubmit={submit}>
      <label>Title<input name="title" maxLength="160" required /></label>
      <label>Justification<textarea name="justification" maxLength="2000" required rows="3" /></label>
      <div className="fields">
        <label>Department<input value={user.department} readOnly /></label>
        <label>Priority<select name="priority" defaultValue="NORMAL">
          <option value="LOW">Low</option><option value="NORMAL">Normal</option><option value="HIGH">High</option>
        </select></label>
        <label>Needed by<input type="date" name="needed_by" /></label>
      </div>
      <fieldset>
        <legend>Line item</legend>
        <label>Description<input name="description" maxLength="160" required /></label>
        <div className="fields">
          <label>Quantity<input type="number" name="quantity" min="1" max="1000000" step="1" required /></label>
          <UnitPriceField label="Estimated unit price (INR)" invalid={priceError} clearError={() => setPriceError(false)} />
        </div>
      </fieldset>
      <ErrorMessage message={error} />
      <button disabled={busy}>{busy ? 'Submitting…' : 'Submit request'}</button>
    </form>
  </main>
}

const auditLabels = {
  REQUEST_CREATED: 'Request created',
  PROCUREMENT_ACCEPTED: 'Procurement accepted the request',
  QUOTE_ADDED: 'Supplier quote added',
  SUPPLIER_SELECTED: 'Supplier selected',
  PO_GENERATED: 'Purchase order generated',
  PO_SUBMITTED: 'Purchase order submitted for approval',
  PO_APPROVED: 'Purchase order approved',
  INVOICE_UPLOADED: 'Supplier invoice uploaded',
  INVOICE_VERIFIED_CLEAN: 'Invoice matched the purchase order',
  EXCEPTIONS_RAISED: 'Invoice mismatches sent for Manager review',
  EXCEPTIONS_APPROVED: 'Invoice approved with exceptions',
  INVOICE_REJECTED: 'Invoice rejected',
  PAYMENT_READY: 'Payment-ready record created',
}

const formatPaise = value => money.format(value / 100)
const percent = new Intl.NumberFormat('en-IN', { style: 'percent', maximumFractionDigits: 2 })

function formatVariance(variance, poAmount) {
  const amount = formatPaise(variance)
  return poAmount === 0 ? amount : amount + ' (' + percent.format(variance / poAmount) + ')'
}

function parsePaise(amount) {
  const [whole, fraction = ''] = amount.split('.')
  return Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
}

const maxUnitPricePaise = 1_000_000_000

function UnitPriceField({ label, required, invalid, clearError }) {
  const errorId = useId()
  return <label>{label}
    <input name="price" inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" required={required}
      aria-invalid={invalid || undefined} aria-describedby={invalid ? errorId : undefined} onInput={clearError} />
    {invalid && <span id={errorId} className="error" role="alert">
      Enter a unit price of {formatPaise(maxUnitPricePaise)} or less.
    </span>}
  </label>
}

function QuoteForm({ perform }) {
  const [priceError, setPriceError] = useState(false)
  return <form id="quote-entry" tabIndex={-1} className="procurement-form" onSubmit={event => {
    event.preventDefault()
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    const price = parsePaise(fields.price)
    if (price > maxUnitPricePaise) {
      setPriceError(true)
      return
    }
    perform('/quotes', {
      supplier: fields.supplier, quantity: Number(fields.quantity),
      unit_price_minor: price, tax_minor: parsePaise(fields.tax),
      delivery_days: Number(fields.delivery), payment_terms: fields.terms,
    })
  }}>
    <div className="fields">
      <label>Supplier<input name="supplier" maxLength="160" required /></label>
      <label>Quantity<input name="quantity" type="number" min="1" max="1000000" required /></label>
      <UnitPriceField label="Unit price (INR)" required invalid={priceError} clearError={() => setPriceError(false)} />
      <label>Tax (INR)<input name="tax" inputMode="decimal" pattern="[0-9]{1,8}([.][0-9]{1,2})?" defaultValue="0" required /></label>
      <label>Delivery days<input name="delivery" type="number" min="0" max="3650" required /></label>
      <label>Payment terms<input name="terms" maxLength="160" required /></label>
    </div>
    <button>Add supplier quote</button>
  </form>
}

function QuoteComparison({ quotes, canSelect, perform }) {
  const [selected, setSelected] = useState('')
  const lowest = Math.min(...quotes.map(quote => quote.total_minor))
  const needsReason = quotes.some(quote => String(quote.id) === selected && quote.total_minor > lowest)
  return <form id="quote-selection" tabIndex={-1} className="procurement-form" onSubmit={event => {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    perform('/select-supplier', { quote_id: Number(selected), reason: fields.get('reason') || '' })
  }}>
    <div className="table-card" tabIndex={0} role="region" aria-label="Supplier quotes">
      <table>
        <thead><tr>
          {canSelect && <th scope="col">Select</th>}
          <th scope="col">Supplier</th><th scope="col">Quantity</th><th scope="col" className="money">Unit price</th>
          <th scope="col" className="money">Tax</th><th scope="col" className="money">Total</th><th scope="col">Delivery</th>
          <th scope="col">Payment terms</th><th scope="col">Status</th>
        </tr></thead>
        <tbody>{quotes.map(quote => <tr key={quote.id}>
          {canSelect && <td><input type="radio" name="quote" value={quote.id}
            aria-label={'Select ' + quote.supplier} checked={selected === String(quote.id)}
            onChange={event => setSelected(event.target.value)} required /></td>}
          <th scope="row">{quote.supplier}</th><td>{quote.quantity}</td>
          <td className="money">{formatPaise(quote.unit_price_minor)}</td><td className="money">{formatPaise(quote.tax_minor)}</td>
          <td className="money">{formatPaise(quote.total_minor)}{quotes.length >= 2 && quote.total_minor === lowest && <small>Lowest total</small>}</td>
          <td>{quote.delivery_days} days</td><td>{quote.payment_terms}</td>
          <td>{{ RECEIVED: 'Received', SELECTED: 'Selected', NOT_SELECTED: 'Not selected' }[quote.status]}
            {quote.selection_reason && <small>{quote.selection_reason}</small>}</td>
        </tr>)}</tbody>
      </table>
    </div>
    {canSelect && <>
      {needsReason && <label>Reason for selecting a higher-priced quote
        <textarea name="reason" rows="2" maxLength="1000" required /></label>}
      <button>Select supplier</button>
    </>}
  </form>
}

function procurementActions(data, user) {
  const procurement = user.role === 'PROCUREMENT_EMPLOYEE'
  const preparing = procurement && data.current_step === 'PO_PREPARATION'
  const addQuote = procurement && data.current_step === 'PROCUREMENT_REVIEW'
  return {
    accept: procurement && data.current_step === 'REQUEST_SUBMITTED',
    addQuote,
    select: addQuote && data.quotes.length >= 2,
    generate: preparing && !data.purchase_order,
    submit: preparing && data.purchase_order?.status === 'DRAFT',
  }
}

function ProcurementWorkflow({ data, user, actions, perform, pending }) {
  const reviewing = data.current_step === 'PROCUREMENT_REVIEW'
  const order = data.purchase_order
  return <section className="card procurement">
    <h2>Procurement and purchase order</h2>
    <fieldset className="workflow-actions" disabled={pending} aria-label="Procurement workflow">
      {(reviewing || data.quotes.length > 0) && <>
        <h3>Supplier quotes</h3>
        {data.quotes.length > 0 && <QuoteComparison quotes={data.quotes}
          canSelect={actions.select} perform={perform} />}
        {actions.addQuote && <QuoteForm perform={perform} />}
      </>}
      {order && <>
        <h3>{order.po_no}</h3>
        <dl>
          <dt>Status</dt><dd>{{ DRAFT: 'Draft', PENDING_APPROVAL: 'Pending approval', APPROVED: 'Approved' }[order.status]}</dd>
          <dt>Supplier</dt><dd>{order.supplier}</dd>
          <dt>Line item</dt><dd>{order.description}</dd>
          <dt>Quantity</dt><dd>{order.quantity}</dd>
          <dt>Unit price</dt><dd>{formatPaise(order.unit_price_minor)}</dd>
          <dt>Tax</dt><dd>{formatPaise(order.tax_minor)}</dd>
          <dt>Total</dt><dd>{formatPaise(order.total_minor)}</dd>
          <dt>Delivery</dt><dd>{order.delivery_days} days</dd>
          <dt>Payment terms</dt><dd>{order.payment_terms}</dd>
          {order.approved_by && <><dt>Approved by</dt><dd>{order.approved_by}</dd></>}
        </dl>
        {user.role === 'MANAGER' && order.status === 'PENDING_APPROVAL' && !order.can_approve &&
          <p>The requester and PO creator cannot approve this purchase order.</p>}
      </>}
    </fieldset>
  </section>
}

const comparisonLabels = {
  supplier: 'Supplier', po_reference: 'PO reference', quantity: 'Quantity',
  unit_price_minor: 'Unit price', total_minor: 'Total',
  duplicate_invoice: 'Original invoice',
}
const invoiceStatuses = { EXCEPTION: 'In review', REJECTED: 'Rejected', PAYMENT_READY: 'Payment ready' }
const paymentBases = { AUTO_VERIFIED: 'Automatically verified', APPROVED_WITH_EXCEPTIONS: 'Approved with exceptions' }

function InvoiceStatus({ status }) {
  const tone = { EXCEPTION: 'status--pending', PAYMENT_READY: 'status--success', REJECTED: 'status--blocked' }
  return <span className={`status ${tone[status] || ''}`}>{invoiceStatuses[status] || status}</span>
}

function stageClass(step) {
  if (step === 'PO_APPROVAL' || step === 'EXCEPTION_REVIEW') return 'status status--pending'
  return step === 'PAYMENT_READY' ? 'status status--success' : 'status'
}

function InvoiceComparison({ comparisons }) {
  return <div className="table-card evidence-table" tabIndex={0} role="region" aria-label="Invoice comparison">
    <table>
      <thead><tr><th scope="col">Field</th><th scope="col">PO</th><th scope="col">Invoice</th>
        <th scope="col">Variance</th><th scope="col">Result</th></tr></thead>
      <tbody>{comparisons.map(row => {
        const monetary = row.field.endsWith('_minor')
        const display = value => monetary ? formatPaise(value) : value
        const duplicate = row.code === 'DUPLICATE_INVOICE'
        return <tr key={row.field}>
          <th scope="row">{comparisonLabels[row.field]}</th>
          <td className={monetary ? 'money' : undefined}>{display(row.po_value)}</td>
          <td className={monetary ? 'money' : undefined}>{display(row.invoice_value)}</td>
          <td className={monetary ? 'money' : undefined}>{row.variance === null ? '—' : monetary
            ? formatVariance(row.variance, row.po_value) : display(row.variance)}</td>
          <td><span className={`status ${duplicate ? 'status--blocked' : row.matches ? 'status--success' : 'status--pending'}`}>
            {duplicate ? 'Duplicate PDF' : row.matches ? 'Match' : 'Mismatch'}
          </span></td>
        </tr>
      })}</tbody>
    </table>
  </div>
}

const conciseMoney = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 2,
})

function InvoiceFindings({ comparisons, pendingReview }) {
  const findings = comparisons.filter(row => !row.matches)
  if (!findings.length) return null
  const total = findings.find(row => row.field === 'total_minor')
  return <div className="invoice-findings">
    <div className="findings-heading">
      <h4>{total
        ? `${conciseMoney.format(Math.abs(total.variance) / 100)} ${total.variance > 0 ? 'above' : 'below'} PO${total.po_value ? ' (' + percent.format(Math.abs(total.variance) / total.po_value) + ')' : ''}`
        : 'Invoice findings'}</h4>
      {pendingReview && <span className="status status--pending">Awaiting Manager review</span>}
    </div>
    <ul>{findings.map(row => {
      if (row.code === 'DUPLICATE_INVOICE') {
        return <li key={row.field} className="blocked-finding"><strong>Duplicate PDF.</strong> Original invoice {row.po_value}.</li>
      }
      if (row.field === 'po_reference') {
        return <li key={row.field}><strong>PO reference mismatch.</strong> Expected {row.po_value}. The invoice references {row.invoice_value}.</li>
      }
      if (row.field.endsWith('_minor')) {
        return <li key={row.field}><strong>{comparisonLabels[row.field]} variance.</strong> PO {formatPaise(row.po_value)}, invoice {formatPaise(row.invoice_value)}. Difference {formatVariance(row.variance, row.po_value)}.</li>
      }
      return <li key={row.field}><strong>{comparisonLabels[row.field]} mismatch.</strong> PO {row.po_value}, invoice {row.invoice_value}.</li>
    })}</ul>
  </div>
}

function InvoiceWorkflow({ data, user, canUpload, perform, pending }) {
  const [invalidCommentInvoice, setInvalidCommentInvoice] = useState(null)
  const commentErrorId = useId()
  return <section className="card procurement">
    <h2>Supplier invoices</h2>
    {canUpload && <form className="procurement-form" onSubmit={event => {
      event.preventDefault()
      perform('/invoices', new FormData(event.currentTarget))
    }}>
      <p className="muted">{data.invoice_parser}</p>
      <label>Invoice PDF<input id="invoice-pdf" type="file" name="file" accept="application/pdf,.pdf" required disabled={pending} /></label>
      <button disabled={pending}>Upload and verify</button>
    </form>}
    {data.invoices.length === 0 && !canUpload && <p>No invoices uploaded.</p>}
    {data.invoices.map(invoice => <article className="invoice-record" id={`invoice-${invoice.id}`} tabIndex={-1} key={invoice.id}>
      <h3>{invoice.fields?.invoice_number || 'Supplier invoice'} <InvoiceStatus status={invoice.status} /></h3>
      {invoice.comparisons && <>
        <InvoiceFindings comparisons={invoice.comparisons} pendingReview={invoice.review?.status === 'PENDING'} />
        <InvoiceComparison comparisons={invoice.comparisons} />
      </>}
      {invoice.review?.comment && <p><strong>{invoice.review.reviewer}</strong> {invoice.review.status.toLowerCase()} the invoice.
        {' '}{invoice.review.comment}</p>}
      {invoice.review?.can_decide && <form className="procurement-form" onSubmit={event => {
        event.preventDefault()
        const fields = new FormData(event.currentTarget)
        const comment = fields.get('comment').trim()
        if (!comment) {
          setInvalidCommentInvoice(invoice.id)
          return
        }
        setInvalidCommentInvoice(null)
        perform('/invoices/' + invoice.id + '/decision', {
          decision: event.nativeEvent.submitter.value, comment,
        })
      }}>
        <label>Manager comment
          <textarea id={`invoice-comment-${invoice.id}`} name="comment" required maxLength="2000" rows="3" disabled={pending}
            aria-invalid={invalidCommentInvoice === invoice.id || undefined}
            aria-describedby={invalidCommentInvoice === invoice.id ? commentErrorId : undefined}
            onInput={() => setInvalidCommentInvoice(null)} onInvalid={() => setInvalidCommentInvoice(invoice.id)} />
          {invalidCommentInvoice === invoice.id &&
            <span id={commentErrorId} className="error" role="alert">Enter a Manager comment.</span>}
        </label>
        {invoice.review.approval_blocked && <p className="error">Duplicate PDFs cannot be approved for payment.</p>}
        <div className="decision-actions">
          {!invoice.review.approval_blocked && <button value="approve" disabled={pending}>Approve with exceptions</button>}
          <button value="reject" disabled={pending} className={invoice.review.approval_blocked ? undefined : 'secondary'}>Reject invoice</button>
        </div>
      </form>}
      {user.role === 'MANAGER' && invoice.review?.status === 'PENDING' && !invoice.review.can_decide &&
        <p>The requester and invoice uploader cannot decide this review.</p>}
    </article>)}
    {data.payment_ready && <article className="invoice-record">
      <h3>Payment-ready record {data.payment_ready.number}</h3>
      {data.payment_ready.number && <dl>
        <dt>Basis</dt><dd>{paymentBases[data.payment_ready.basis]}</dd>
        <dt>Approved amount</dt><dd>{formatPaise(data.payment_ready.approved_amount_minor)}</dd>
        <dt>PO amount</dt><dd>{formatPaise(data.payment_ready.po_amount_minor)}</dd>
        <dt>Variance</dt><dd>{formatVariance(data.payment_ready.variance_minor, data.payment_ready.po_amount_minor)}</dd>
      </dl>}
    </article>}
  </section>
}

function TimelineEvidence({ evidence }) {
  if (!evidence) return null
  return <details className="timeline-evidence">
    <summary>View evidence</summary>
    {evidence.invoice_number && <p>Invoice {evidence.invoice_number}</p>}
    {evidence.parser && <p>{evidence.parser}</p>}
    {evidence.comparisons && <InvoiceComparison comparisons={evidence.comparisons} />}
    {evidence.comment && <p>{evidence.comment}</p>}
    {evidence.payment_number && <dl>
      <dt>Record</dt><dd>{evidence.payment_number}</dd>
      <dt>Basis</dt><dd>{paymentBases[evidence.basis]}</dd>
      <dt>PO amount</dt><dd>{formatPaise(evidence.po_amount_minor)}</dd>
      <dt>Invoice amount</dt><dd>{formatPaise(evidence.invoice_amount_minor)}</dd>
      <dt>Variance</dt><dd>{formatVariance(evidence.variance_minor, evidence.po_amount_minor)}</dd>
    </dl>}
  </details>
}

function passportNextAction(data, user, procurement, canUpload) {
  if (data.status === 'COMPLETED') return { text: 'The payment-ready record has been created.' }
  if (procurement.accept) return { text: 'Accept the request to start collecting supplier quotes.', label: 'Accept request', endpoint: '/accept' }
  if (procurement.select) return { text: 'Compare the supplier quotes and select a supplier.', label: 'Compare quotes', target: 'quote-selection' }
  if (procurement.addQuote) return { text: 'Add quotes from at least two suppliers, then select a supplier.', label: 'Enter a supplier quote', target: 'quote-entry' }
  if (procurement.generate) return { text: 'Generate a purchase order from the selected quote.', label: 'Generate purchase order', endpoint: '/purchase-order' }
  if (procurement.submit) return { text: 'Submit the draft purchase order for Manager approval.', label: 'Submit for approval', endpoint: '/purchase-order/submit' }
  if (data.purchase_order?.can_approve) return { text: 'Review and approve the purchase order.', label: 'Approve purchase order', endpoint: '/purchase-order/approve' }
  if (canUpload) return { text: 'Upload the supplier invoice PDF to verify it against the purchase order.', label: 'Choose invoice PDF', target: 'invoice-pdf' }

  const invoice = data.invoices.find(record => record.review?.status === 'PENDING')
  if (invoice?.review.can_decide) {
    return {
      text: invoice.review.approval_blocked
        ? 'Reject the duplicate invoice with a comment so Finance can upload a replacement.'
        : 'Review the invoice findings, then approve or reject the invoice with a comment.',
      label: invoice.review.approval_blocked ? 'Review duplicate' : 'Review invoice',
      target: `invoice-comment-${invoice.id}`,
    }
  }
  if (user.role === 'MANAGER' && (data.current_step === 'PO_APPROVAL' || invoice)) {
    return { text: 'An eligible Manager needs to complete this review.' }
  }
  return { text: data.waiting_on_department
    ? `Wait for ${data.waiting_on_department} to take the next action.`
    : 'Check the workflow for the latest status.' }
}

function Passport({ user }) {
  const { passportNo } = useParams()
  const { hash } = useLocation()
  const path = '/passports/' + encodeURIComponent(passportNo)
  const [revision, setRevision] = useState(0)
  const [pending, setPending] = useState(false)
  const [actionError, setActionError] = useState('')
  const { data, error } = useResource(path, revision)

  useEffect(() => {
    if (!data || !/^#invoice-\d+$/.test(hash)) return
    const invoice = document.getElementById(hash.slice(1))
    invoice?.focus({ preventScroll: true })
    invoice?.scrollIntoView({ block: 'start' })
  }, [data, hash])

  async function perform(action, payload = {}) {
    if (pending) return
    setPending(true)
    setActionError('')
    try {
      await api(path + action, payload)
      setRevision(previous => previous + 1)
    } catch (failure) {
      setActionError(failure.message)
    } finally {
      setPending(false)
    }
  }
  if (!data) return <main><ErrorMessage message={error} />{!error && <p>Loading passport…</p>}</main>
  const currentIndex = steps.findIndex(([step]) => step === data.current_step)
  const procurement = procurementActions(data, user)
  const canUpload = user.role === 'FINANCE_EMPLOYEE' && data.current_step === 'AWAITING_INVOICE'
  const nextAction = passportNextAction(data, user, procurement, canUpload)
  return <main>
    <Link className="back-link" to="/requests">← Purchase requests</Link>
    <section className="card passport-header" aria-label="Passport overview">
    <div className="heading">
      <div><p className="passport-id">Request Passport / {data.passport_no}</p><h1>{data.title}</h1>
        <p className="muted">{data.requester} · {data.department} · {time.format(new Date(data.created_at))}</p></div>
      <span className={data.status === 'COMPLETED' ? 'status status--success' : 'status'}>
        {{ OPEN: 'Open', COMPLETED: 'Completed' }[data.status] || data.status}
      </span>
    </div>
    <dl className="passport-summary">
      <div><dt>Current stage</dt><dd><span className={stageClass(data.current_step)}>
        {labels[data.current_step] || data.current_step}
      </span></dd></div>
      <div><dt>Waiting on</dt><dd>{data.waiting_on_department || 'None'}</dd>
        {data.waiting_reason && <dd className="muted">{data.waiting_reason}</dd>}</div>
      <div><dt>Next action</dt><dd>{nextAction.text}
        {nextAction.label && <button className="next-action" disabled={pending} onClick={() => {
          if (nextAction.endpoint) perform(nextAction.endpoint)
          else document.getElementById(nextAction.target)?.focus()
        }}>{nextAction.label}</button>}
      </dd></div>
    </dl>
    <ErrorMessage message={actionError} />
    {pending && <p role="status">Saving change…</p>}
    </section>
    {data.purchase_order?.status === 'APPROVED' &&
      <InvoiceWorkflow data={data} user={user} canUpload={canUpload} perform={perform} pending={pending} />}
    <section className="card procurement">
      <h2>Workflow</h2>
      <ol className="steps">{steps.map(([step, label], index) => <li key={step}
        aria-current={index === currentIndex ? 'step' : undefined}>
        <strong>{label}</strong><small>{data.status === 'COMPLETED' || index < currentIndex ? 'Done' : index === currentIndex ? 'Current' : 'Pending'}</small>
      </li>)}</ol>
    </section>
    {(user.role === 'PROCUREMENT_EMPLOYEE' || data.current_step !== 'REQUEST_SUBMITTED') &&
      <ProcurementWorkflow data={data} user={user} actions={procurement} perform={perform} pending={pending} />}
    <div className="columns">
      <section className="card">
        <h2>Purchase request</h2>
        <p className="muted">{data.request_no} · {data.request_status === 'SUBMITTED' ? 'Submitted' : data.request_status}</p>
        <p>{data.justification}</p>
        <dl>
          <dt>Priority</dt><dd className="priority">{data.priority.toLowerCase()}</dd>
          {data.needed_by && <><dt>Needed by</dt><dd>{data.needed_by}</dd></>}
          <dt>Line item</dt><dd>{data.item.description}</dd>
          <dt>Quantity</dt><dd>{data.item.quantity}</dd>
          {data.item.estimated_unit_price_minor !== null &&
            <><dt>Estimated unit price</dt><dd>{money.format(data.item.estimated_unit_price_minor / 100)}</dd></>}
        </dl>
      </section>
      <section className="card">
        <h2>Audit timeline</h2>
        <ol className="timeline">{data.timeline.map(entry => <li key={entry.id}>
          <strong>{auditLabels[entry.event_type] || entry.event_type}</strong>
          <div className="timeline-meta"><span>{entry.actor}</span>
            <time dateTime={entry.created_at}>{time.format(new Date(entry.created_at))}</time></div>
          <TimelineEvidence evidence={entry.evidence} />
        </li>)}</ol>
      </section>
    </div>
  </main>
}

function Header({ user, onLogout }) {
  const navigate = useNavigate()
  function search(event) {
    event.preventDefault()
    const number = new FormData(event.currentTarget).get('passport').trim().toUpperCase()
    if (number) navigate('/passports/' + encodeURIComponent(number))
  }
  return <header><nav>
    <Link className="brand" to="/requests">ZYVEX</Link>
    <form onSubmit={search} role="search">
      <input name="passport" aria-label="Passport ID" placeholder="Search Passport ID" required />
      <button className="secondary">Search</button>
    </form>
    <div className="account"><span>{user.name} · {user.department}</span>
      <button className="secondary" onClick={onLogout}>Sign out</button></div>
  </nav></header>
}

function App() {
  const [session, setSession] = useState(() => ({
    checking: Boolean(sessionStorage.getItem(tokenKey)),
  }))
  useEffect(() => {
    const controller = new AbortController()
    const clear = () => setSession({})
    window.addEventListener('zyvex-session-expired', clear)
    if (sessionStorage.getItem(tokenKey)) {
      api('/auth/me', undefined, controller.signal)
        .then(user => setSession({ user }))
        .catch(() => { if (!controller.signal.aborted) clear() })
    }
    return () => {
      controller.abort()
      window.removeEventListener('zyvex-session-expired', clear)
    }
  }, [])
  if (session.checking) return <main><p>Checking session…</p></main>
  if (!session.user) return <Login onLogin={user => setSession({ user })} />
  const { user } = session
  return <>
    <Header user={user} onLogout={() => {
      sessionStorage.removeItem(tokenKey)
      setSession({})
    }} />
    <Routes>
      <Route path="/requests" element={<RequestList user={user} />} />
      <Route path="/requests/new" element={<NewRequest user={user} />} />
      <Route path="/passports/:passportNo" element={<Passport user={user} />} />
      <Route path="*" element={<Navigate to="/requests" replace />} />
    </Routes>
  </>
}

createRoot(document.getElementById('root')).render(<BrowserRouter><App /></BrowserRouter>)





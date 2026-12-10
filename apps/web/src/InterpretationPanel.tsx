import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { CompareRequest, GraphLocation } from './graph'
import { fetchInterpretation, type InterpretationMode, type InterpretationResult } from './interpretation'

type InterpretationState =
  | { status: 'idle' | 'loading' }
  | { status: 'error'; message: string }
  | { status: 'received'; reply: InterpretationResult; base: CompareRequest | null }

interface PanelProps {
  currentScenario: CompareRequest | null
  departures: GraphLocation[]
  destinations: GraphLocation[]
  comparing: boolean
  onApply: (scenario: CompareRequest) => void
}

function sameScenario(left: CompareRequest | null, right: CompareRequest | null): boolean {
  return left === right || (left !== null && right !== null && left.origin === right.origin &&
    left.destination === right.destination && left.max_extra_distance_pct === right.max_extra_distance_pct)
}

function EvidenceQuote({ quote }: { quote: string | null }) {
  return quote ? <p className="evidence-quote"><q>{quote}</q></p> : null
}

interface ReviewProps {
  reply: InterpretationResult
  scenario: CompareRequest
  departures: GraphLocation[]
  destinations: GraphLocation[]
  comparing: boolean
  onApply: (draft: CompareRequest) => void
}

function InterpretationReview({ reply, scenario, departures, destinations, comparing, onApply }: ReviewProps) {
  const [origin, setOrigin] = useState(scenario.origin)
  const [destination, setDestination] = useState(scenario.destination)
  const [limit, setLimit] = useState(String(scenario.max_extra_distance_pct))
  const refining = reply.mode === 'refine'

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const percentage = Number(limit)
    if (!limit || !Number.isFinite(percentage) || percentage < 0) return
    onApply({ origin, destination, max_extra_distance_pct: percentage })
  }

  return (
    <form className="interpretation-review" onSubmit={apply} aria-labelledby="review-interpretation-heading">
      <h3 id="review-interpretation-heading">Review interpretation</h3>
      {refining && <p className="field-description">Departure and destination come from the current comparison.</p>}
      <div className="endpoint-fields">
        <div>
          <label className="field">
            <span>Suggested departure</span>
            <select value={origin} onChange={(event) => setOrigin(event.currentTarget.value)} disabled={refining} required>
              {departures.map(({ alias }) => <option key={alias} value={alias}>{alias}</option>)}
            </select>
          </label>
          {origin === scenario.origin && <EvidenceQuote quote={reply.evidence.origin} />}
        </div>
        <div>
          <label className="field">
            <span>Suggested destination</span>
            <select value={destination} onChange={(event) => setDestination(event.currentTarget.value)} disabled={refining} required>
              {destinations.map(({ alias }) => <option key={alias} value={alias}>{alias}</option>)}
            </select>
          </label>
          {destination === scenario.destination && <EvidenceQuote quote={reply.evidence.destination} />}
        </div>
      </div>
      <div className="field limit-field">
        <label htmlFor="suggested-distance-limit">Suggested max. extra distance</label>
        <span className="percentage-input">
          <input id="suggested-distance-limit" type="number" min="0" step="any" value={limit} onChange={(event) => setLimit(event.currentTarget.value)} required />
          <span aria-hidden="true">%</span>
        </span>
      </div>
      {Number(limit) === scenario.max_extra_distance_pct && <EvidenceQuote quote={reply.evidence.max_extra_distance_pct} />}
      <button className="primary-button" type="submit" disabled={comparing}>
        Apply and compare <span className="button-arrow" aria-hidden="true">→</span>
      </button>
    </form>
  )
}

export default function InterpretationPanel({ currentScenario, departures, destinations, comparing, onApply }: PanelProps) {
  const [mode, setMode] = useState<InterpretationMode>('new')
  const [text, setText] = useState('')
  const [state, setState] = useState<InterpretationState>({ status: 'idle' })
  const pending = useRef<AbortController | null>(null)

  useEffect(() => () => pending.current?.abort(), [])

  function reset() {
    pending.current?.abort()
    setState({ status: 'idle' })
  }

  function changeMode(nextMode: InterpretationMode) {
    if (mode === nextMode) return
    reset()
    setText('')
    setMode(nextMode)
  }

  async function interpret(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const base = mode === 'refine' ? currentScenario : null
    if (!text.trim() || (mode === 'refine' && base === null)) return
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setState({ status: 'loading' })

    try {
      const reply = await fetchInterpretation({ text, mode, ...(base ? { current_scenario: base } : {}) }, controller.signal)
      if (!controller.signal.aborted) setState({ status: 'received', reply, base })
    } catch (error) {
      if (!controller.signal.aborted) {
        setState({ status: 'error', message: error instanceof Error ? error.message : 'Interpretation failed. Try the manual form.' })
      }
    }
  }

  const reply = state.status === 'received' ? state.reply : null
  const stale = state.status === 'received' && reply?.mode === 'refine' && !sameScenario(state.base, currentScenario)
  const hasReview = !stale && reply?.status === 'ready'

  function apply(draft: CompareRequest) {
    if (stale) return
    onApply(reply?.mode === 'refine' && currentScenario
      ? { ...currentScenario, max_extra_distance_pct: draft.max_extra_distance_pct }
      : draft)
    reset()
  }

  return (
    <section className="scenario-panel interpretation-panel" aria-labelledby="natural-language-heading">
      <div className="section-heading">
        <h2 id="natural-language-heading">Natural language</h2>
        <span className="model-label">Gemini LLM</span>
      </div>
      <div className="interpretation-modes" role="group" aria-label="Request type">
        <button type="button" aria-pressed={mode === 'new'} onClick={() => changeMode('new')}>New request</button>
        <button type="button" aria-pressed={mode === 'refine'} onClick={() => changeMode('refine')} disabled={!currentScenario}>Refine limit</button>
      </div>
      <form onSubmit={interpret} aria-busy={state.status === 'loading'}>
        <label className="field">
          <span>Describe your scenario</span>
          <textarea
            value={text}
            onChange={(event) => { reset(); setText(event.currentTarget.value) }}
            placeholder={mode === 'new' ? 'From V7 to D3, allow at most 10% extra distance.' : '%5’e indir'}
            rows={2}
            maxLength={800}
            required
          />
        </label>
        <button
          className={hasReview ? 'secondary-button interpret-button' : 'primary-button interpret-button'}
          type="submit"
          disabled={!text.trim() || state.status === 'loading' || (mode === 'refine' && !currentScenario)}
        >
          Interpret request
          <span className={state.status === 'loading' ? 'button-spinner' : 'button-arrow'} aria-hidden="true">
            {state.status === 'loading' ? null : '→'}
          </span>
        </button>
      </form>
      {state.status === 'loading' && <p className="inline-status" role="status">Interpreting request…</p>}
      {state.status === 'error' && <p className="inline-status error" role="alert">{state.message}</p>}
      {stale && <p className="inline-status" role="status">The comparison changed. Interpret the follow-up again for the current scenario.</p>}
      {!stale && reply?.message && <p className="inline-status" role="status">{reply.message}</p>}
      {hasReview && reply.scenario && (
        <InterpretationReview reply={reply} scenario={reply.scenario} departures={departures} destinations={destinations} comparing={comparing} onApply={apply} />
      )}
    </section>
  )
}

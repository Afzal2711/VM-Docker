import { useEffect, useRef, useState } from 'react'
import Icon from './Icon'
import { useEscape } from '../utils/hooks'
import { useApp } from '../context/AppContext'
import { useAskAssistant } from '../hooks/useAskAssistant'
import { CITATION_ICONS, suggestedQuestions } from '../data/assistantPrompts'

function Answer({ reply }) {
  const conversational = reply.verdict === 'general'
  return <div className="ai-message">
    <p>{reply.answer}</p>
    {reply.citations.map((c, i) => <div className="citation" key={`${c.node_id}-${i}`}>
      <Icon name={CITATION_ICONS[c.node_label] || 'book'} size={14}/>
      <span><b>{c.node_id}</b><small>{c.title || c.node_label}</small><q>{c.quote}</q></span>
    </div>)}
    {reply.follow_up
      ? <div className="chat-contact"><Icon name="user" size={13}/><span><small>{reply.grounded ? 'Questions about this policy? Contact' : 'Not covered by policy. Contact'}</small><b>{reply.follow_up}</b></span></div>
      : !reply.grounded && !conversational && <p className="chat-note">No approved policy text supports a direct answer. Please check with the Compliance team.</p>}
  </div>
}

export default function Chat({ close }) {
  const { user } = useApp()
  const firstName = user?.name?.split(' ')[0]
  const ask = useAskAssistant()
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const bodyRef = useRef(null)
  useEscape(close)

  useEffect(() => {
    const el = bodyRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [messages, ask.isPending])

  const send = text => {
    const trimmed = text.trim()
    if (!trimmed || ask.isPending) return
    setMessages(m => [...m, { from: 'user', text: trimmed }])
    setQuestion('')
    ask.mutate({ question: trimmed }, {
      onSuccess: reply => setMessages(m => [...m, { from: 'ai', reply }]),
      onError: error => setMessages(m => [...m, { from: 'error', text: error.message }]),
    })
  }

  return <div className="chat-panel" role="dialog" aria-label="Ask Aegis">
    <div className="chat-head"><span className="icon-box"><Icon name="sparkle"/></span><div><b>Ask Aegis</b><small>Policies and live workflow data</small></div>
      {messages.length > 0 && <button onClick={() => { setMessages([]); ask.reset() }} title="Clear conversation" aria-label="Clear conversation"><Icon name="refresh" size={15}/></button>}
      <button onClick={close} title="Close" aria-label="Close"><Icon name="close"/></button>
    </div>
    <div className="chat-body" ref={bodyRef}>
      <div className="ai-message">Hi{firstName ? ` ${firstName}` : ''}, I’m Aegis. Ask about approved policies, review workload, regulations, or action assignments. I’ll cite the policy or live workspace records behind my answer.</div>
      {!messages.length && <div className="chip-list">{suggestedQuestions.map(s => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}</div>}
      {messages.map((m, i) => {
        if (m.from === 'user') return <div className="user-message" key={i}>{m.text}</div>
        if (m.from === 'error') return <div className="ai-message chat-error" key={i} role="alert"><Icon name="alert" size={13}/> {m.text}</div>
        return <Answer key={i} reply={m.reply}/>
      })}
      {ask.isPending && <div className="ai-message typing" aria-label="Aegis is typing"><i/><i/><i/></div>}
    </div>
    <div className="chat-input"><input value={question} onChange={e => setQuestion(e.target.value)} placeholder="Ask about a policy or workspace..." onKeyDown={e => e.key === 'Enter' && send(question)} autoFocus/><button disabled={!question.trim() || ask.isPending} onClick={() => send(question)} aria-label="Send"><Icon name="send"/></button></div>
  </div>
}

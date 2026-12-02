import { useRef, useState } from 'react'
import Icon from './Icon'
import { initialsOf, useOutsideClick } from '../utils/hooks'

// Compact custom dropdown for picking an owner: avatar, name and role per option,
// with keyboard support (arrows, Home/End, Enter, Escape) and outside-click closing.
export default function OwnerSelect({ id, value, options, onChange, disabled = false }) {
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const ref = useRef(null)
  const current = options.find(o => o.name === value)
  useOutsideClick(ref, () => setOpen(false), open)

  const openMenu = () => {
    setActive(Math.max(0, options.findIndex(o => o.name === value)))
    setOpen(true)
  }
  const choose = name => {
    setOpen(false)
    if (name !== value) onChange(name)
  }
  const onKeyDown = e => {
    if (disabled) return
    if (!open) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); openMenu() }
      return
    }
    const last = options.length - 1
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(i => (i >= last ? 0 : i + 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(i => (i <= 0 ? last : i - 1)) }
    else if (e.key === 'Home') { e.preventDefault(); setActive(0) }
    else if (e.key === 'End') { e.preventDefault(); setActive(last) }
    else if (e.key === 'Enter') { e.preventDefault(); choose(options[active].name) }
    else if (e.key === 'Escape' || e.key === 'Tab') setOpen(false)
  }

  return <div className={`owner-dd ${open ? 'open' : ''}`} ref={ref} onKeyDown={onKeyDown}>
    <button
      type="button"
      id={id}
      className={`owner-select ${disabled ? 'locked' : ''}`}
      disabled={disabled}
      aria-haspopup="listbox"
      aria-expanded={open}
      aria-activedescendant={open ? `${id}-opt-${active}` : undefined}
      onClick={() => (open ? setOpen(false) : openMenu())}
    >
      <span className="avatar">{initialsOf(value)}</span>
      <span><b>{value}</b><small>{current?.role || 'Responsible owner'}</small></span>
      <Icon name="down" size={15}/>
    </button>
    {open && <div className="owner-menu" role="listbox" aria-labelledby={id}>
      {options.map((o, i) => <button
        type="button"
        key={o.name}
        id={`${id}-opt-${i}`}
        role="option"
        aria-selected={o.name === value}
        tabIndex={-1}
        className={`owner-option ${i === active ? 'active' : ''} ${o.name === value ? 'selected' : ''}`}
        onMouseEnter={() => setActive(i)}
        onClick={() => choose(o.name)}
      >
        <span className="avatar">{initialsOf(o.name)}</span>
        <span><b>{o.name}</b><small>{o.role}</small></span>
        {o.name === value && <Icon name="check" size={14}/>}
      </button>)}
    </div>}
  </div>
}

import { createPortal } from 'react-dom'

// Renders its children directly under document.body, so a dialog's full-window backdrop covers the whole window.
// Without this, an ancestor inside the page (a transformed or clipped container) becomes the reference box for
// position: fixed, and the backdrop and dialog are cut off at that container's edge.
export default function Portal({ children }) {
  return createPortal(children, document.body)
}

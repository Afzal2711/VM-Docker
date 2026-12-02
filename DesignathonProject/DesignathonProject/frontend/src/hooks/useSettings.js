import { useState } from 'react'
import { defaultSettings } from '../data/seed'

// Mocked: system settings are not stored by the backend yet.
export function useSettings() {
  const [settings, setSettings] = useState(defaultSettings)
  return { settings, setSettings }
}

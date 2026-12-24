import { TerminalPanel } from '../components/TerminalPanel'
import { ProjectPanelPage } from './ProjectPanelPage'

export function TerminalPage() {
  return (
    <ProjectPanelPage title="Terminal" renderPanel={(projectId) => <TerminalPanel projectId={projectId} />} />
  )
}
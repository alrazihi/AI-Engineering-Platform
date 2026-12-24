import { GitPanel } from '../components/GitPanel'
import { ProjectPanelPage } from './ProjectPanelPage'

export function GitPage() {
  return (
    <ProjectPanelPage title="Git" renderPanel={(projectId) => <GitPanel projectId={projectId} />} />
  )
}
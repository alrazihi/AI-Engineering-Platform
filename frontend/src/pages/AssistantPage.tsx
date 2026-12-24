import { AIAssistant } from '../components/AIAssistant'
import { ProjectPanelPage } from './ProjectPanelPage'

export function AssistantPage() {
  return (
    <ProjectPanelPage title="AI Assistant" renderPanel={(projectId) => <AIAssistant projectId={projectId} />} />
  )
}
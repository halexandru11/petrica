import { createFileRoute } from '@tanstack/react-router'
import { Workflow } from '@/components/workflow'

export const Route = createFileRoute('/')({
  component: Workflow,
})

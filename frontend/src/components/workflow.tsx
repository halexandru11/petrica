import { IconDownload, IconFileUpload } from '@tabler/icons-react'
import { useMutation } from '@tanstack/react-query'
import { useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { ModeToggle } from '@/components/mode-toggle'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Spinner } from '@/components/ui/spinner'
import { Textarea } from '@/components/ui/textarea'
import { generate, reformulate } from '@/lib/api'
import type { Review } from '@/lib/api.gen'
import { createBpmnViewer } from '@/lib/bpmn-viewer'
import { downloadText } from '@/lib/download'
import { cn } from '@/lib/utils'

interface Status {
  message: string
  problem: boolean
}

interface Download {
  filename: string
  xml: string
}

function problems(messages: string[]): Status {
  return { message: messages.join('\n'), problem: messages.length > 0 }
}

function failure(error: Error): Status {
  return { message: error.message, problem: true }
}

export function Workflow() {
  const canvas = useRef<HTMLDivElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const [viewer] = useState(createBpmnViewer)
  const [description, setDescription] = useState('')
  const [review, setReview] = useState<Review | null>(null)
  const [reviewed, setReviewed] = useState('')
  const [status, setStatus] = useState<Status>({ message: '', problem: false })
  const [download, setDownload] = useState<Download | null>(null)
  const [opening, setOpening] = useState(false)

  function clearDiagram() {
    setDownload(null)
    viewer.clear()
  }

  const reformulation = useMutation({
    mutationFn: reformulate,
    onMutate: () => {
      setReview(null)
      clearDiagram()
      setStatus({ message: 'Reformulating…', problem: false })
    },
    onSuccess: (result) => {
      setReview(result)
      setReviewed(result.text)
      setStatus(problems(result.problems))
    },
    onError: (error) => setStatus(failure(error)),
  })

  const generation = useMutation({
    mutationFn: generate,
    onMutate: () => {
      clearDiagram()
      setStatus({ message: 'Generating diagram…', problem: false })
    },
    onSuccess: async (result) => {
      const messages = [...result.problems]
      if (result.xml !== null) {
        setDownload({ filename: result.diagram ?? 'process.bpmn', xml: result.xml })
        try {
          await viewer.show(canvas.current, result.xml)
        } catch (error) {
          messages.push(error instanceof Error ? error.message : String(error))
        }
      }
      if (result.status === 'partial')
        messages.unshift('Generation failed. Showing a partial diagram.')
      if (result.status === 'failed') messages.unshift('Generation failed.')
      setStatus(problems(messages))
    },
    onError: (error) => setStatus(failure(error)),
  })

  const busy = reformulation.isPending || generation.isPending || opening

  function submitDescription(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    reformulation.mutate({ text: description })
  }

  function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (review) generation.mutate({ review, text: reviewed })
  }

  async function openFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setOpening(true)
    clearDiagram()
    try {
      await viewer.show(canvas.current, await file.text())
      setStatus({ message: file.name, problem: false })
    } catch (error) {
      setStatus(failure(error instanceof Error ? error : new Error(String(error))))
    } finally {
      setOpening(false)
    }
  }

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-8">
      <header className="flex items-center justify-between gap-4">
        <h1 className="font-heading text-3xl font-semibold">Petrica</h1>
        <ModeToggle />
      </header>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardContent>
            <form className="flex flex-col gap-3" onSubmit={submitDescription}>
              <Label htmlFor="description">Process description</Label>
              <Textarea
                className="min-h-36"
                id="description"
                onChange={(event) => setDescription(event.target.value)}
                placeholder="Describe the steps, decisions, and how the process ends…"
                required
                value={description}
              />
              <Button className="self-start" disabled={busy} type="submit">
                Reformulate
              </Button>
            </form>
          </CardContent>
        </Card>

        {review && (
          <Card>
            <CardContent>
              <form className="flex flex-col gap-3" onSubmit={submitReview}>
                <Label htmlFor="reviewed">Review and edit the reformulation</Label>
                <Textarea
                  autoFocus
                  className="min-h-36"
                  id="reviewed"
                  onChange={(event) => setReviewed(event.target.value)}
                  required
                  value={reviewed}
                />
                <Button className="self-start" disabled={busy} type="submit">
                  Generate BPMN
                </Button>
              </form>
            </CardContent>
          </Card>
        )}
      </div>

      <p
        aria-live="polite"
        className={cn(
          'flex min-h-6 items-center gap-2 whitespace-pre-line',
          status.problem && 'text-destructive',
        )}
        role="status"
      >
        {busy && <Spinner aria-hidden role="presentation" />}
        {status.message}
      </p>

      <Card>
        <CardHeader className="flex flex-wrap items-center gap-3">
          <CardTitle className="mr-auto">
            <h2>BPMN diagram</h2>
          </CardTitle>
          <input
            accept=".bpmn,.xml"
            aria-label="Open BPMN file"
            className="hidden"
            disabled={busy}
            onChange={openFile}
            ref={fileInput}
            type="file"
          />
          <Button
            disabled={busy}
            onClick={() => fileInput.current?.click()}
            type="button"
            variant="outline"
          >
            <IconFileUpload />
            Open BPMN file
          </Button>
          {download && (
            <Button
              onClick={() => downloadText(download.filename, download.xml, 'application/xml')}
              type="button"
            >
              <IconDownload />
              {download.filename.endsWith('.partial.bpmn')
                ? 'Download partial BPMN'
                : 'Download BPMN'}
            </Button>
          )}
        </CardHeader>
        <CardContent>
          <div className="h-[min(60vh,32rem)] min-h-72 rounded-md border bg-white" ref={canvas} />
        </CardContent>
      </Card>
    </main>
  )
}

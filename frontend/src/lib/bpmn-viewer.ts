import type NavigatedViewer from 'bpmn-js/lib/NavigatedViewer'

interface Canvas {
  zoom(level: 'fit-viewport'): void
}

/** Shows BPMN XML in a container. bpmn-js loads on first use because it needs the DOM. */
export function createBpmnViewer() {
  let viewer: NavigatedViewer | undefined

  return {
    async show(element: HTMLElement | null, xml: string) {
      if (!viewer) {
        if (!element) throw new Error('The diagram container is not mounted.')
        const { default: Viewer } = await import('bpmn-js/lib/NavigatedViewer')
        viewer = new Viewer({ container: element })
      }
      await viewer.importXML(xml)
      viewer.get<Canvas>('canvas').zoom('fit-viewport')
    },
    clear() {
      viewer?.clear()
    },
  }
}

import { createRootRoute, HeadContent, Outlet, Scripts } from '@tanstack/react-router'
import diagramCss from 'bpmn-js/dist/assets/diagram-js.css?url'
import { ThemeProvider } from 'next-themes'
import type { ReactNode } from 'react'
import appCss from '@/styles.css?url'

export const Route = createRootRoute({
  // SPA mode: the server renders only the HTML shell, the page renders in the browser.
  ssr: false,
  head: () => ({
    meta: [
      { charSet: 'utf-8' },
      { name: 'viewport', content: 'width=device-width, initial-scale=1' },
      { title: 'Petrica' },
    ],
    links: [
      { rel: 'stylesheet', href: appCss },
      { rel: 'stylesheet', href: diagramCss },
    ],
  }),
  shellComponent: RootDocument,
  component: Outlet,
})

function RootDocument({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <HeadContent />
      </head>
      <body>
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          disableTransitionOnChange
          enableSystem
          storageKey="petrica-theme"
        >
          {children}
        </ThemeProvider>
        <Scripts />
      </body>
    </html>
  )
}

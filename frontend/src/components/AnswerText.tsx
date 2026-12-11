import type { ReactNode } from 'react'
import { lineRange, type Citation } from '../api'

// Renders the small markdown subset Gemini uses in answers (paragraphs, lists, fenced code,
// `code`, **bold**) and turns citation markers like [1] or [1, 3] into links to GitHub.
// Hand-written instead of a markdown library: one dependency less, and [n] needs custom handling anyway.

type Block =
  | { kind: 'code'; text: string }
  | { kind: 'list'; ordered: boolean; items: string[] }
  | { kind: 'paragraph'; text: string }

const LIST_ITEM = /^\s*(?:[-*]|(\d+)\.)\s+(.*)$/
const INLINE = /(`[^`]+`|\*\*[^*]+\*\*|\[\d+(?:\s*,\s*\d+)*\])/g

interface Props {
  text: string
  citations: Citation[]
}

export function AnswerText({ text, citations }: Props) {
  const byNumber = new Map(citations.map((citation) => [citation.n, citation]))
  return (
    <div className="space-y-3 text-sm leading-relaxed">
      {parseBlocks(text).map((block, index) => renderBlock(block, index, byNumber))}
    </div>
  )
}

function parseBlocks(text: string): Block[] {
  const blocks: Block[] = []
  const lines = text.replace(/\r\n/g, '\n').split('\n')
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    if (line.trim().startsWith('```')) {
      const code: string[] = []
      i++
      while (i < lines.length && !lines[i].trim().startsWith('```')) code.push(lines[i++])
      i++ // closing fence (or end of text)
      blocks.push({ kind: 'code', text: code.join('\n') })
    } else if (LIST_ITEM.test(line)) {
      const ordered = LIST_ITEM.exec(line)?.[1] !== undefined
      const items: string[] = []
      while (i < lines.length && LIST_ITEM.test(lines[i])) items.push(LIST_ITEM.exec(lines[i++])?.[2] ?? '')
      blocks.push({ kind: 'list', ordered, items })
    } else if (line.trim() === '') {
      i++
    } else {
      const paragraph: string[] = []
      while (i < lines.length && lines[i].trim() !== '' && !LIST_ITEM.test(lines[i]) && !lines[i].trim().startsWith('```')) {
        paragraph.push(lines[i++].replace(/^#+\s*/, '')) // headings shown as plain text
      }
      blocks.push({ kind: 'paragraph', text: paragraph.join(' ') })
    }
  }
  return blocks
}

function renderBlock(block: Block, key: number, byNumber: Map<number, Citation>): ReactNode {
  if (block.kind === 'code') {
    return (
      <pre key={key} className="overflow-x-auto rounded-lg border border-line bg-black/80 p-3 font-mono text-xs leading-relaxed text-body">
        <code>{block.text}</code>
      </pre>
    )
  }
  if (block.kind === 'list') {
    const items = block.items.map((item, index) => <li key={index}>{renderInline(item, byNumber)}</li>)
    return block.ordered ? (
      <ol key={key} className="list-decimal space-y-1 pl-5">{items}</ol>
    ) : (
      <ul key={key} className="list-disc space-y-1 pl-5">{items}</ul>
    )
  }
  return <p key={key}>{renderInline(block.text, byNumber)}</p>
}

function renderInline(text: string, byNumber: Map<number, Citation>): ReactNode[] {
  return text.split(INLINE).map((part, index) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length > 1) {
      return (
        <code key={index} className="rounded bg-white/5 px-1 py-0.5 font-mono text-[0.85em] text-body [overflow-wrap:anywhere]">
          {part.slice(1, -1)}
        </code>
      )
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={index}>{part.slice(2, -2)}</strong>
    }
    if (/^\[\d+(?:\s*,\s*\d+)*\]$/.test(part)) {
      return <CitationMarks key={index} raw={part} byNumber={byNumber} />
    }
    return part
  })
}

function CitationMarks({ raw, byNumber }: { raw: string; byNumber: Map<number, Citation> }) {
  const numbers = raw.slice(1, -1).split(',').map((n) => Number(n.trim()))
  if (!numbers.some((n) => byNumber.has(n))) return <>{raw}</> // e.g. code like scores[1]
  return (
    <span className="whitespace-nowrap">
      {numbers.map((n, index) => {
        const citation = byNumber.get(n)
        if (!citation) return null
        return (
          <a
            key={n}
            href={citation.url}
            target="_blank"
            rel="noreferrer"
            title={`${citation.file_path}${lineRange(citation)}`}
            className="ml-0.5 inline-flex h-4 min-w-4 items-center justify-center rounded bg-accent/15 px-1 align-text-top text-[10px] font-semibold text-accent-soft no-underline hover:bg-accent-strong hover:text-white"
          >
            {/* hidden comma: copied text and screen readers get "1, 3", not "13" */}
            {index > 0 && <span className="sr-only">, </span>}
            {n}
          </a>
        )
      })}
    </span>
  )
}

import LoadState from '../LoadState'
import { useSourceDocument } from '../../hooks/useSourceDocument'
import { useSourceFile } from '../../hooks/useSourceFile'

// The original PDF in the browser's own PDF viewer (zoom, search, page thumbnails and printing included).
function PdfViewer({ source }) {
  const file = useSourceFile(source.id, source.name)
  if (!file.url) return <LoadState queries={[file]} label="Opening the PDF…"/>
  return <iframe className="pdf-frame" src={`${file.url}#view=FitH`} title={source.name}/>
}

// Every worksheet of a spreadsheet, as a table.
function Worksheets({ sourceId }) {
  const query = useSourceDocument(sourceId)
  if (!query.data) return <LoadState queries={[query]} label="Reading the workbook…"/>

  return <div className="document-view">
    {query.data.sheets.map(sheet => <section key={sheet.name} className="doc-page">
      <header>Worksheet · {sheet.name} <small>{sheet.rows.length} row{sheet.rows.length === 1 ? '' : 's'}</small></header>
      <div className="doc-table"><table>
        <thead><tr>{sheet.header.map((cell, index) => <th key={index}>{cell}</th>)}</tr></thead>
        <tbody>{sheet.rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column}>{cell}</td>)}</tr>)}</tbody>
      </table></div>
    </section>)}
  </div>
}

// The whole source document: a PDF viewer for PDFs, tables for spreadsheets.
export default function SourceDocument({ source }) {
  return source.kind === 'pdf'
    ? <div className="source-pane pdf-pane"><PdfViewer source={source}/></div>
    : <div className="source-pane"><Worksheets sourceId={source.id}/></div>
}

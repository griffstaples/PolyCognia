import ReactMarkdown from 'react-markdown';
import { Link } from 'react-router-dom';

// Links to app pages (the chat links to e.g. /exam?topic=3) open in-app; others open in a new tab.
export default function Markdown({ children }: { children: string }) {
  return (
    <div className="chat-markdown">
      <ReactMarkdown
        components={{
          a: ({ href = '', children }) =>
            href.startsWith('/') ? (
              <Link to={href}>{children}</Link>
            ) : (
              <a href={href} target="_blank" rel="noreferrer">{children}</a>
            ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}

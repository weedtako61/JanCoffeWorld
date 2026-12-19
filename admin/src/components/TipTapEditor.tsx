import { useEffect } from 'react';
import { EditorContent, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';

export default function TipTapEditor(props: { value: string; onChange: (html: string) => void }) {
  const editor = useEditor({
    extensions: [StarterKit],
    content: props.value || '',
    immediatelyRender: false,
    onUpdate: ({ editor: current }) => props.onChange(current.getHTML())
  });
  useEffect(() => {
    if (editor && editor.getHTML() !== (props.value || '')) editor.commands.setContent(props.value || '');
  }, [editor, props.value]);
  if (!editor) return <div className="editor-loading">Загружаем редактор…</div>;
  const actions = [
    ['B', () => editor.chain().focus().toggleBold().run(), editor.isActive('bold')],
    ['I', () => editor.chain().focus().toggleItalic().run(), editor.isActive('italic')],
    ['H2', () => editor.chain().focus().toggleHeading({ level: 2 }).run(), editor.isActive('heading', { level: 2 })],
    ['• Список', () => editor.chain().focus().toggleBulletList().run(), editor.isActive('bulletList')],
    ['1. Список', () => editor.chain().focus().toggleOrderedList().run(), editor.isActive('orderedList')]
  ] as const;
  return <div className="tiptap-shell">
    <div className="editor-toolbar">{actions.map(([label, run, active]) => <button type="button" key={label} className={active ? 'editor-tool active' : 'editor-tool'} onClick={run}>{label}</button>)}</div>
    <EditorContent editor={editor} className="tiptap-content" />
  </div>;
}
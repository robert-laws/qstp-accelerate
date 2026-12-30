// Streamlit Cloud nests the app in a same-origin frame. Changing both the
// frame and the public URL adds two history entries and breaks Forward.
// Leave the frame on the page it loaded and route the public document only.
export default function({setStateValue}) {
  if (location.hostname !== 'mizan-ai-demo.streamlit.app' || parent === window) return;
  try {
    if (parent.location.origin !== location.origin) return;
  } catch { return; }
  const paths = new Map([
    ['home', '/'], ['audit', '/audit'], ['sample', '/sample'], ['deadlines', '/deadlines']
  ]);
  function select(event) {
    const path = paths.get(event.detail);
    if (!path) return;
    event.preventDefault();
    if (parent.location.pathname === path) return;
    parent.history.pushState(null, '', path);
    setStateValue('route', event.detail);
  }
  function restore() {
    for (const [route, path] of paths) {
      if (parent.location.pathname === path) {
        setStateValue('route', route);
        break;
      }
    }
  }
  window.addEventListener('mizan:route', select);
  parent.addEventListener('popstate', restore);
  return () => {
    window.removeEventListener('mizan:route', select);
    parent.removeEventListener('popstate', restore);
  };
}

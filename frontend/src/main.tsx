import {createRoot} from 'react-dom/client';
import {WorkspaceApp} from './overview/WorkspaceApp';
import './styles.css';

const root = document.getElementById('root');
if (!root) throw new Error('Missing application root');
createRoot(root).render(<WorkspaceApp />);

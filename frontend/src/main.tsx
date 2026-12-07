import {createRoot} from 'react-dom/client';
import {Discover} from './discovery/Discover';
import './styles.css';

const root = document.getElementById('root');
if (!root) throw new Error('Missing application root');
createRoot(root).render(<Discover />);

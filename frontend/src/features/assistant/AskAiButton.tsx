import {Icon} from '../../ui/Icon';
import './assistant.css';

/** The single global entry point to the Ask AI drawer. */
export function AskAiButton({open,onToggle,disabled,reason,buttonRef}:{open:boolean;onToggle:()=>void;disabled?:boolean;reason?:string;buttonRef?:(node:HTMLButtonElement|null)=>void}){
  return <button type="button" ref={buttonRef} className={'ws-ai-trigger secondary'+(open?' is-open':'')} aria-expanded={open}
    aria-controls="workspace-ai" aria-label="Ask AI" disabled={disabled} title={disabled?reason:undefined} onClick={onToggle}>
    <Icon name="assistant"/><span>Ask AI</span>
  </button>;
}

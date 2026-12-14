import {Icon} from './Icon';
import {initials} from '../company-profile/intelligence';
import {avatarAppearance} from './avatarAppearance';
import './businessAvatar.css';

export function BusinessAvatar({id,name,industry,large=false}:{id:string;name:string;industry:string|null;large?:boolean}){
  const {icon,background,color}=avatarAppearance(id,industry);
  return <span className={`business-avatar${large?' business-avatar-large':''}`} style={{background,color}} aria-hidden="true">
    {icon?<Icon name={icon}/>:initials(name)}
  </span>;
}

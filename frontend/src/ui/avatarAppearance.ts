import type {IconName} from './Icon';

const categories=[
  [/\b(accounting|accountancy|bookkeeping|finance|financial|tax)\b/i,'accounting','#e8ede5','#476044'],
  [/\b(dental|dentistry|healthcare|medical|hospital|clinic)\b/i,'health','#e0edf1','#286276'],
  [/\b(software|technology|it services|saas)\b/i,'software','#e9e5f2','#66518c'],
  [/\b(wellness|fitness|yoga|spa)\b/i,'wellness','#e7eddd','#556839'],
  [/\b(retail|ecommerce|e-commerce|shop)\b/i,'retail','#f3e8d9','#805225'],
  [/\b(manufacturing|fabrication|industrial|factory)\b/i,'manufacturing','#e5e8ed','#46566c'],
] as const satisfies readonly (readonly [RegExp,IconName,string,string])[];

export function avatarAppearance(id:string,industry:string|null){
  const match=categories.find(([pattern])=>pattern.test(industry??''));
  const hash=Array.from(id).reduce((n,c)=>(Math.imul(n,31)+c.codePointAt(0)!)>>>0,0);
  const [, ,background,color]=match??categories[hash%categories.length];
  return {icon:match?.[1],background,color};
}

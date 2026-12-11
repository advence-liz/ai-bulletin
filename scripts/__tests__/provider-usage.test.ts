import { describe, it, expect, vi } from 'vitest';
import { OpenAICompatibleProvider } from '../../vendor/agents-radar/src/providers/openai-compatible.ts';

class FixtureProvider extends OpenAICompatibleProvider {
  readonly name = 'fixture';
  constructor() { super({ apiKey: 'fixture-no-network', model: 'fixture', baseURL: 'https://example.test' }); }
  mock(response: unknown) { return vi.spyOn(this.client.chat.completions, 'create').mockResolvedValue(response as never); }
}
const response = (usage?: unknown) => ({ model:'reported-model',choices:[{finish_reason:'stop',message:{content:'{"ok":true}'}}],usage });

describe('provider records measured token components, never invented money',()=>{
  it('returns documented measured usage and explicit JSON output limit',async()=>{
    const provider=new FixtureProvider();
    const mock=provider.mock(response({prompt_tokens:100,completion_tokens:20,total_tokens:120,prompt_cache_hit_tokens:40,prompt_cache_miss_tokens:60}));
    const result=await provider.callWithUsage('public fixture',2500,true);
    expect(result.usage).toEqual({prompt_tokens:100,completion_tokens:20,total_tokens:120,prompt_cache_hit_tokens:40,prompt_cache_miss_tokens:60});
    expect(result.model).toBe('reported-model');expect(mock).toHaveBeenCalledTimes(1);
    expect(mock.mock.calls[0][0]).toMatchObject({max_tokens:2500,response_format:{type:'json_object'}});
  });
  it('missing or inconsistent usage stays unknown, not zero',async()=>{
    for(const usage of [undefined,{prompt_tokens:100,completion_tokens:20,total_tokens:100},{prompt_tokens:-1,completion_tokens:20,total_tokens:19}]){
      const provider=new FixtureProvider();provider.mock(response(usage));
      expect((await provider.callWithUsage('public',100)).usage).toBeNull();
    }
  });
  it('invalid cache components are unknown rather than impossible input counts',async()=>{
    const provider=new FixtureProvider();provider.mock(response({prompt_tokens:100,completion_tokens:20,total_tokens:120,prompt_cache_hit_tokens:150,prompt_cache_miss_tokens:0}));
    const usage=(await provider.callWithUsage('public',100)).usage!;
    expect(usage.prompt_cache_hit_tokens).toBeNull();expect(usage.prompt_cache_miss_tokens).toBeNull();
  });
  it('legacy string call preserves behavior and does not force JSON mode',async()=>{
    const provider=new FixtureProvider();const mock=provider.mock(response());
    expect(await provider.call('public',100)).toBe('{"ok":true}');
    expect(mock.mock.calls[0][0]).not.toHaveProperty('response_format');
  });
  it('incomplete response fails without a second call',async()=>{
    const provider=new FixtureProvider();const mock=provider.mock({...response({prompt_tokens:100,completion_tokens:20,total_tokens:120}),choices:[{finish_reason:'length',message:{content:'partial'}}]});
    await expect(provider.callWithUsage('public',100)).rejects.toMatchObject({message:'Incomplete model response',model:'reported-model',usage:{total_tokens:120}});expect(mock).toHaveBeenCalledTimes(1);
  });
});

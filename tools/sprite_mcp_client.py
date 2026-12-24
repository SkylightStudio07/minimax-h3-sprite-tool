"""Real MCP Streamable HTTP client for smoke tests and non-GUI integrations.

Credentials live in an ignored local JSON file, never command-line arguments.
"""
import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def call(credential_file,tool=None,arguments=None,url=None):
    credentials=json.loads(Path(credential_file).read_text(encoding='utf-8'))
    async with httpx2.AsyncClient(headers={'Authorization':'Bearer '+credentials['token']},timeout=660) as http:
        async with streamable_http_client(url or credentials['url'],http_client=http) as (read,write):
            async with ClientSession(read,write,read_timeout_seconds=660) as session:
                await session.initialize()
                if not tool:
                    result=await session.list_tools()
                    return dict(tools=[t.model_dump(mode='json',by_alias=True) for t in result.tools])
                result=await session.call_tool(tool,arguments or {})
                if result.is_error:
                    raise RuntimeError('; '.join(c.text for c in result.content if hasattr(c,'text')))
                return result.structured_content or dict(content=[c.model_dump(mode='json',by_alias=True) for c in result.content])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--credential-file',required=True)
    parser.add_argument('--url')
    parser.add_argument('--tool')
    parser.add_argument('--args-file')
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    logging.basicConfig(level=logging.WARNING)
    params=json.loads(Path(args.args_file).read_text(encoding='utf-8')) if args.args_file else {}
    result=asyncio.run(call(args.credential_file,args.tool,params,args.url))
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    # No credentials, image bytes or signed URLs on stdout.
    print(json.dumps(dict(output=str(output),jobId=result.get('jobId') or result.get('id'),state=result.get('state'),toolCount=len(result.get('tools',[]))),ensure_ascii=False))


if __name__=='__main__':main()

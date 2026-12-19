import csv
import io
import json
import os
from pathlib import Path
from flask import Flask, Response, abort, jsonify, render_template, request, send_file
from storage import Store
from english import EnglishStore
from evidence import archive_index, read_source
import mimetypes
import gzip
import re

def create_app(store=None):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    store = EnglishStore(store or Store())
    # Startup migration/seed is performed once by start.sh, before workers start.
    projects = store.projects()
    # Hosting availability changes independently of immutable evaluation records.
    hosting = json.loads((Path(__file__).parent / 'config/hosting.json').read_text())
    for project in projects:
        project.update(hosting.get(project['slug'], {}))
    by_slug = {p['slug']: p for p in projects}
    workflows = json.loads((Path(__file__).parent / 'config/workflows.json').read_text())
    for workflow in workflows:
        workflow['count'] = sum(slug in by_slug for slug in workflow['projects'])
    for p in projects:
        p['workflows'] = [w['id'] for w in workflows if p['slug'] in w['projects']]
    totals = {'tests': sum(p['metrics']['total'] for p in projects), 'passed': sum(p['metrics']['counts']['PASS'] for p in projects), 'assessed': sum(p['metrics']['assessed'] for p in projects), 'blocked': sum(p['metrics']['counts']['BLOCKED'] for p in projects), 'not_run': sum(p['metrics']['counts']['NOT_RUN'] for p in projects)}

    @app.after_request
    def secure(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data: https://raw.githubusercontent.com; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'public, max-age=60'
        return response

    @app.template_filter('rate')
    def rate(value):
        return '—' if value is None else f'{value:.1f}%'

    @app.route('/')
    def home():
        active = request.args.get('workflow', '')
        if active not in {w['id'] for w in workflows}:
            active = ''
        query = request.args.get('q', '').strip()[:250]
        visible = [p['slug'] for p in projects if (not active or active in p['workflows']) and query.casefold() in ' '.join(p[k] for k in ('reference', 'name', 'category', 'description')).casefold()]
        return render_template('index.html', projects=projects, totals=totals, snapshot=store.catalog, page='overview', workflows=workflows, active_workflow=active, project_query=query, visible_projects=visible)

    @app.route('/projects/<slug>')
    def project(slug):
        p = by_slug.get(slug)
        if not p:
            abort(404)
        return render_template('project.html', project=p, projects=projects, snapshot=store.catalog, page='project')

    @app.route('/api/projects')
    def api_projects():
        return jsonify({'as_of': store.catalog['as_of'], 'snapshot': store.snapshot_id, 'projects': projects})

    @app.route('/api/tests/<slug>')
    def api_tests(slug):
        if slug not in by_slug:
            abort(404)
        rows = store.cases(slug)
        query = request.args.get('q', '').strip().casefold()[:250]
        for key in ('status', 'difficulty', 'module'):
            val = request.args.get(key)
            if val:
                rows = [r for r in rows if r[key] == val]
        if query:
            rows = [r for r in rows if query in ' '.join(str(r[k]) for k in ('id', 'title', 'module', 'observed', 'reason')).casefold()]
        try:
            page = max(1, int(request.args.get('page', '1')))
            limit = min(100, max(1, int(request.args.get('limit', '25'))))
        except ValueError:
            return jsonify(error='Page and limit must be integers.'), 400
        count = len(rows)
        page = min(page, max(1, (count + limit - 1) // limit))
        selected = rows[(page - 1) * limit:page * limit]
        return jsonify({'total': count, 'page': page, 'limit': limit, 'tests': selected, 'snapshot': store.snapshot_id})

    @app.route('/api/tests/<slug>/<test_id>')
    def api_test(slug, test_id):
        if slug not in by_slug:
            abort(404)
        found = store.detail(slug, test_id)
        if not found:
            abort(404)
        return jsonify(found)

    @app.route('/projects/<slug>/tests/<test_id>')
    def case_page(slug, test_id):
        if slug not in by_slug: abort(404)
        detail=store.detail(slug,test_id)
        if not detail: abort(404)
        return render_template('_case_details.html' if request.args.get('fragment')=='1' else 'case.html', project=by_slug[slug], test=detail, page='case')

    @app.route('/sources/<slug>')
    def sources(slug):
        if slug not in by_slug: abort(404)
        try: meta=archive_index(slug)
        except KeyError: abort(404)
        query=request.args.get('q','').strip()[:250]
        entries=[e for e in meta['entries'] if query.casefold() in e['path'].casefold()]
        try: page=max(1,int(request.args.get('page',1)))
        except ValueError: page=1
        pages=max(1,(len(entries)+99)//100);page=min(page,pages)
        return render_template('sources.html',project=by_slug[slug],entries=entries[(page-1)*100:page*100],query=query,total=len(entries),position=page,pages=pages,page='sources')

    @app.route('/source/<slug>/<sha>/<name>')
    def source(slug,sha,name):
        if slug not in by_slug: abort(404)
        try:
            meta=archive_index(slug)
            entry=next(e for e in meta['entries'] if e.get('sha256')==sha and e['name']==name)
            body=read_source(slug,sha)
        except (KeyError,StopIteration):abort(404)
        extension=Path(name).suffix.lower()
        inline=extension in ('.jpg','.jpeg','.png','.webp','.json','.jsonl','.txt','.md','.log')
        mime=({'jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png','webp':'image/webp','json':'application/json'}.get(extension[1:]) or ('text/plain; charset=utf-8' if inline else 'application/octet-stream'))
        response=send_file(io.BytesIO(body),mimetype=mime,download_name=name,as_attachment=not inline,etag=sha,max_age=31536000)
        response.headers['Cache-Control']='public, max-age=31536000, immutable'
        return response

    @app.route('/download/<slug>/details.jsonl.gz')
    def download_details(slug):
        if slug not in by_slug: abort(404)
        return send_file(Path(__file__).parent/'data/english/details'/f'{slug}.jsonl.gz',as_attachment=True,download_name=f'{slug}-complete-records-en.jsonl.gz')

    @app.route('/download/<slug>/source-index.json')
    def download_index(slug):
        if slug not in by_slug: abort(404)
        return jsonify(archive_index(slug))

    @app.route('/download/<slug>.<fmt>')
    def download(slug, fmt):
        if slug not in by_slug or fmt not in ('json', 'csv'):
            abort(404)
        rows = store.cases(slug)
        if fmt == 'json':
            content = json.dumps({'project': by_slug[slug], 'as_of': store.catalog['as_of'], 'snapshot': store.snapshot_id, 'tests': rows}, ensure_ascii=False, indent=2)
            mime = 'application/json'
        else:
            output = io.StringIO(newline='')
            fields = ['id', 'title', 'module', 'difficulty', 'status', 'optional', 'observed', 'reason', 'recorded_at', 'definition_source', 'result_source']
            writer = csv.DictWriter(output, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                safe = {}
                for k in fields:
                    value = str(row[k])
                    # Prevent spreadsheet formula execution on exported cells.
                    safe[k] = "'" + value if value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else value
                writer.writerow(safe)
            content, mime = output.getvalue(), 'text/csv'
        return Response(content, mimetype=mime, headers={'Content-Disposition': f'attachment; filename="{slug}-tests.{fmt}"'})

    @app.route('/healthz')
    def health():
        return jsonify(status='ok', snapshot=store.snapshot_id)

    @app.route('/api/status')
    def status():
        try:
            return jsonify(store.status())
        except Exception:
            app.logger.error('Database readiness check failed')
            return jsonify(status='database unavailable'), 503

    @app.errorhandler(404)
    def not_found(_):
        return render_template('error.html', message='This page or test could not be found.', page='error'), 404

    @app.errorhandler(500)
    def failed(_):
        if request.path.startswith('/api/'):
            return jsonify(error='Data is temporarily unavailable. Please try again.'), 503
        return render_template('error.html', message='Data is temporarily unavailable. Please try again.', page='error'), 503

    return app

if __name__ == '__main__':
    create_app().run(host='0.0.0.0', port=int(os.environ.get('PORT', 10000)))

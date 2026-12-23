# GitHub REST API: list repository issues

`GET /repos/{owner}/{repo}/issues` returns a JSON array of issues. `state=open` selects open ones and `per_page` sets the page size, at most 100.

Results are paginated. When there are more, the response has a `Link` header such as `<https://api.github.com/repositories/1/issues?page=2>; rel="next", <https://api.github.com/repositories/1/issues?page=5>; rel="last"`. Request the `rel="next"` URL exactly as given until a response has no `next` link. Do not build page URLs yourself.

GitHub treats every pull request as an issue, so this endpoint returns both. Pull requests have a `pull_request` key.

Send `Authorization: Bearer <token>` with every request, including the ones for further pages.

References: [list repository issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues) and [pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api).

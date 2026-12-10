import os
import re
import time
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import quote, urlencode, urlsplit

import httpx

from . import core
from .media import media_file, public_url

LINKEDIN = "https://api.linkedin.com"
LINKEDIN_AUTH = "https://www.linkedin.com/oauth/v2"
META_VERSION = os.getenv("META_GRAPH_VERSION","v26.0")
GRAPH = f"https://graph.facebook.com/{META_VERSION}"
LINKEDIN_VERSION = os.getenv("LINKEDIN_VERSION","202609")


class SocialError(RuntimeError):
    def __init__(self, message, *, retryable=False, uncertain=False, expired=False):
        super().__init__(message)
        self.retryable = retryable
        self.uncertain = uncertain
        self.expired = expired


@dataclass
class AccountChoice:
    external_id: str
    label: str
    token: str
    refresh_token: str | None
    expires_at: str | None
    scopes: list[str]


def credentials(platform):
    names = ("LINKEDIN_CLIENT_ID","LINKEDIN_CLIENT_SECRET") if platform == "linkedin" else ("META_APP_ID","META_APP_SECRET")
    return tuple(os.getenv(name,"") for name in names)


def scopes(platform):
    if platform == "linkedin":
        return os.getenv("LINKEDIN_SCOPES","openid profile w_member_social").split()
    common = ["pages_show_list","pages_read_engagement"]
    # Comment automation reads comments and answers them as the Page or professional account.
    if platform == "instagram":
        return common + ["instagram_basic","instagram_content_publish","instagram_manage_comments"]
    return common + ["pages_manage_posts","pages_read_user_content","pages_manage_engagement"]


def oauth_callback(platform):
    return f"{core.ORIGIN}/api/oauth/{platform}/callback"


def authorization_url(platform, state):
    client_id, secret = credentials(platform)
    if not client_id or not secret:
        raise SocialError(f"{platform.title()} OAuth credentials are missing from the server configuration.")
    target = f"{LINKEDIN_AUTH}/authorization" if platform=="linkedin" else f"https://www.facebook.com/{META_VERSION}/dialog/oauth"
    return target + "?" + urlencode({
        "client_id":client_id,"redirect_uri":oauth_callback(platform),"state":state,
        "response_type":"code","scope":(" " if platform=="linkedin" else ",").join(scopes(platform))
    })


def call(method, url, *, token=None, actual_publish=False, linkedin=False, **kwargs):
    headers = kwargs.pop("headers", {})
    if token:
        headers["Authorization"] = "Bearer " + token
    if linkedin:
        headers.update({"LinkedIn-Version":LINKEDIN_VERSION,"X-Restli-Protocol-Version":"2.0.0"})
    try:
        with httpx.Client(timeout=20,trust_env=False) as client:
            response = client.request(method, url, headers=headers, **kwargs)
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        raise SocialError("Could not connect to the platform.", retryable=True) from exc
    except httpx.RequestError as exc:
        raise SocialError("The platform response was interrupted.", retryable=not actual_publish,
                          uncertain=actual_publish) from exc
    if 200 <= response.status_code < 300:
        return response
    code = None
    try:
        error = response.json().get("error",{})
        code = error.get("code") if isinstance(error,dict) else None
    except (ValueError, AttributeError):
        pass
    status = response.status_code
    expired = status == 401 or code in (102,190)
    throttled = status == 429 or code in (4,17,32,613)
    retryable = not expired and (throttled or (not actual_publish and status >= 500))
    uncertain = actual_publish and not throttled and status >= 500
    reason = (" Reauthorize the account." if expired else
              " Check the account role, granted permissions and app approval." if status == 403 or code in (10,200) else
              " The platform did not confirm whether the post was published." if uncertain else "")
    raise SocialError(f"Platform request returned HTTP {status}" + (f" (code {code})." if code else ".") + reason,
                      retryable=retryable, uncertain=uncertain, expired=expired)


def json_body(response, actual_publish=False):
    try:
        body = response.json()
        if isinstance(body, dict):
            return body
    except ValueError:
        pass
    raise SocialError("The platform returned an unreadable response.", uncertain=actual_publish)


def expiry(token):
    expires = token.get("expires_in")
    return (core.utcnow()+timedelta(seconds=int(expires))).isoformat() if expires else None


def exchange(platform, code):
    client_id, secret = credentials(platform)
    if not client_id or not secret:
        raise SocialError("OAuth credentials are missing.")
    data = {"client_id":client_id,"client_secret":secret,"code":code,"redirect_uri":oauth_callback(platform),
            "grant_type":"authorization_code"}
    if platform=="linkedin":
        tokens = json_body(call("POST",f"{LINKEDIN_AUTH}/accessToken",data=data))
        access = tokens["access_token"]
        granted = tokens.get("scope"," ".join(scopes(platform))).replace(","," ").split()
        profile = json_body(call("GET",f"{LINKEDIN}/v2/userinfo",token=access))
        choices = []
        if "w_member_social" in granted:
            choices.append(AccountChoice("urn:li:person:" + profile["sub"],profile.get("name","LinkedIn profile"),
                                         access,tokens.get("refresh_token"),expiry(tokens),granted))
        if "w_organization_social" in granted:
            try:
                acl = json_body(call("GET",f"{LINKEDIN}/rest/organizationAcls",token=access,linkedin=True,
                                     params={"q":"roleAssignee","role":"ADMINISTRATOR","state":"APPROVED","count":100}))
                for row in acl.get("elements",[]):
                    org = row.get("organization") or row.get("organizationTarget")
                    if org and re.fullmatch(r"urn:li:organization:\d+",org):
                        choices.append(AccountChoice(org,"LinkedIn organization " + org.rsplit(":",1)[-1],
                                                    access,tokens.get("refresh_token"),expiry(tokens),granted))
            except SocialError:
                if not choices:
                    raise
        return choices

    tokens = json_body(call("GET",f"{GRAPH}/oauth/access_token",params=data))
    longer = json_body(call("GET",f"{GRAPH}/oauth/access_token",params={
        "grant_type":"fb_exchange_token","client_id":client_id,"client_secret":secret,
        "fb_exchange_token":tokens["access_token"]
    }))
    access = longer["access_token"]
    grants = json_body(call("GET",f"{GRAPH}/me/permissions",token=access))
    granted = [item["permission"] for item in grants.get("data",[]) if item["status"]=="granted"]
    if set(scopes(platform)) - set(granted):
        raise SocialError("Required Meta permissions were declined or have not been granted to this app.")
    page_fields = "id,name,access_token,tasks"
    if platform == "instagram":
        page_fields += ",instagram_business_account{id,username}"
    params = {"fields":page_fields,"limit":100}
    choices = []
    for _ in range(10):
        result = json_body(call("GET",f"{GRAPH}/me/accounts",token=access,params=params))
        for page in result.get("data",[]):
            if not page.get("access_token"):
                continue
            if platform=="facebook":
                target, label = page["id"],page["name"]
            else:
                instagram = page.get("instagram_business_account")
                if not instagram:
                    continue
                target,label = instagram["id"],instagram.get("username",page["name"])
            choices.append(AccountChoice(str(target),label,page["access_token"],None,None,granted))
        paging = result.get("paging",{})
        cursor = paging.get("cursors",{}).get("after")
        if not paging.get("next") or not cursor:
            break
        params["after"] = cursor
    return choices


def refreshed(account):
    refresh = account["refresh_token"]
    expires = account["expires_at"]
    access = core.cipher().decrypt(account["token"].encode()).decode()
    if not expires or expires > core.utcnow() + timedelta(minutes=2):
        return access, None
    if account["platform"] != "linkedin" or not refresh:
        if expires <= core.utcnow():
            raise SocialError("The account token has expired. Reconnect it in Social accounts.",expired=True)
        return access,None
    client_id, secret = credentials("linkedin")
    if not client_id or not secret:
        raise SocialError("LinkedIn credentials are missing. Reconnect after configuring credentials.")
    data = {"grant_type":"refresh_token","client_id":client_id,"client_secret":secret,
            "refresh_token":core.cipher().decrypt(refresh.encode()).decode()}
    result = json_body(call("POST",f"{LINKEDIN_AUTH}/accessToken",data=data))
    return result["access_token"],(result["access_token"],result.get("refresh_token",data["refresh_token"]),expiry(result))


def post_text(post):
    return "\n\n".join(filter(None,(post["caption"]," ".join(post["hashtags"]))))


def remote_id(response, *, actual_publish=True):
    item = json_body(response, actual_publish).get("id")
    if not item:
        raise SocialError("The platform did not provide a publication ID.", uncertain=actual_publish)
    return str(item)


def instagram_ready(container, token):
    for _ in range(12):
        result = json_body(call("GET",f"{GRAPH}/{container}",token=token,params={"fields":"status_code"}))
        if result.get("status_code") == "FINISHED":
            return
        if result.get("status_code") in {"ERROR","EXPIRED"}:
            raise SocialError("Instagram could not ingest the image. Check the HTTPS media origin and image format.")
        time.sleep(2)
    raise SocialError("Instagram is still processing the media container.", retryable=True)


def publish(post, account, token):
    target = quote(account["external_id"],safe="")
    text = post_text(post)
    ids = post["media_ids"]
    platform = post["platform"]
    if platform == "instagram":
        if not core.MEDIA_ORIGIN:
            raise SocialError("Instagram requires a reachable HTTPS public media origin.")
        urls = [public_url(post["business_id"],media_id) for media_id in ids]
        if not urls:
            raise SocialError("Instagram needs at least one JPEG image.")
        if len(urls)==1:
            parent = {"image_url":urls[0],"caption":text}
        else:
            children = []
            for url in urls:
                child = remote_id(call("POST",f"{GRAPH}/{target}/media", token=token,
                                  data={"image_url":url,"is_carousel_item":"true"}), actual_publish=False)
                instagram_ready(child,token)
                children.append(child)
            parent = {"media_type":"CAROUSEL","children":",".join(children),"caption":text}
        container = remote_id(call("POST",f"{GRAPH}/{target}/media",token=token,data=parent),actual_publish=False)
        instagram_ready(container,token)
        result = remote_id(call("POST",f"{GRAPH}/{target}/media_publish",token=token,
                                data={"creation_id":container},actual_publish=True))
        return result, {"id":result,"container_id":container}

    path = None
    if ids:
        with core.db() as conn:
            path = media_file(conn,post["business_id"],ids[0])

    if platform == "facebook":
        if path:
            with path.open("rb") as image:
                response = call("POST",f"{GRAPH}/{target}/photos", token=token, actual_publish=True,
                                data={"message":text},files={"source":("creative.jpg",image,"image/jpeg")})
            result = json_body(response,True)
            external_id = result.get("post_id") or result.get("id")
            if not external_id:
                raise SocialError("Facebook did not provide a publication ID.",uncertain=True)
            return str(external_id), {key:result[key] for key in ("post_id","id") if key in result}
        external_id = remote_id(call("POST",f"{GRAPH}/{target}/feed",token=token,
                                     data={"message":text},actual_publish=True))
        return external_id, {"id":external_id}

    body = {"author":account["external_id"],"commentary":text,"visibility":"PUBLIC",
            "distribution":{"feedDistribution":"MAIN_FEED","targetEntities":[],"thirdPartyDistributionChannels":[]},
            "lifecycleState":"PUBLISHED","isReshareDisabledByAuthor":False}
    if path:
        asset = json_body(call("POST",f"{LINKEDIN}/rest/images",linkedin=True,token=token,
                               params={"action":"initializeUpload"},json={"initializeUploadRequest":{"owner":account["external_id"]}}))["value"]
        upload = urlsplit(asset["uploadUrl"])
        domain = upload.hostname or ""
        if upload.scheme != "https" or not (domain=="linkedin.com" or domain.endswith(".linkedin.com")) or upload.username:
            raise SocialError("LinkedIn returned an unexpected upload endpoint.")
        call("PUT",asset["uploadUrl"],token=token,content=path.read_bytes(),headers={"Content-Type":"image/jpeg"})
        body["content"] = {"media":{"id":asset["image"],"altText":post["topic"][:120]}}
    response = call("POST",f"{LINKEDIN}/rest/posts",linkedin=True,token=token,json=body,actual_publish=True)
    external_id = response.headers.get("x-restli-id")
    if not external_id:
        raise SocialError("LinkedIn did not provide a publication ID.",uncertain=True)
    return external_id, {"id":external_id}


def insights(platform, external_id, account, token):
    target = quote(external_id,safe="")
    if platform == "instagram":
        counts = json_body(call("GET",f"{GRAPH}/{target}",token=token,params={"fields":"like_count,comments_count"}))
        values = {label:counts[key] for label,key in (("likes","like_count"),("comments","comments_count")) if key in counts}
        try:
            data = json_body(call("GET",f"{GRAPH}/{target}/insights",token=token,params={"metric":"reach"}))
            for metric in data.get("data",[]):
                if metric.get("name") == "reach" and metric.get("values"):
                    values["reach"] = metric["values"][0]["value"]
        except SocialError as exc:
            if exc.expired:
                raise
        return values
    if platform == "facebook":
        values = json_body(call("GET",f"{GRAPH}/{target}",token=token,params={
            "fields":"reactions.limit(0).summary(true),comments.limit(0).summary(true)"}))
        return {label:values[key]["summary"]["total_count"] for label,key in
                (("reactions","reactions"),("comments","comments")) if "total_count" in values.get(key,{}).get("summary",{})}
    if not account["external_id"].startswith("urn:li:organization:"):
        raise SocialError("LinkedIn member analytics require a separate approved analytics product.")
    stats = json_body(call("GET",f"{LINKEDIN}/rest/organizationalEntityShareStatistics",token=token,linkedin=True,
                      params={"q":"organizationalEntity","organizationalEntity":account["external_id"],
                              "ugcPosts[0]" if external_id.startswith("urn:li:ugcPost:") else "shares[0]":external_id}))
    values = (stats.get("elements") or [{}])[0].get("totalShareStatistics",{})
    return {label:values[key] for label,key in (("impressions","impressionCount"),("likes","likeCount"),
                     ("comments","commentCount"),("clicks","clickCount"),("shares","shareCount")) if key in values}


def comments(platform, external_id, token, limit=50):
    """Top-level comments on a published post, newest first, as plain dicts."""
    target = quote(external_id,safe="")
    if platform == "facebook":
        body = json_body(call("GET",f"{GRAPH}/{target}/comments",token=token,params={
            "fields":"id,from{id,name},message,created_time","filter":"toplevel","order":"reverse_chronological","limit":limit}))
        return [{"id":str(item["id"]),"author":item.get("from",{}).get("name",""),"author_id":str(item.get("from",{}).get("id","")),
                 "message":item.get("message",""),"created":item.get("created_time")} for item in body.get("data",[]) if item.get("message")]
    if platform == "instagram":
        body = json_body(call("GET",f"{GRAPH}/{target}/comments",token=token,params={
            "fields":"id,text,username,timestamp,from{id,username}","limit":limit}))
        return [{"id":str(item["id"]),"author":item.get("username") or item.get("from",{}).get("username",""),
                 "author_id":str(item.get("from",{}).get("id","")),"message":item.get("text",""),"created":item.get("timestamp")}
                for item in body.get("data",[]) if item.get("text")]
    raise SocialError("Comment automation supports Facebook and Instagram.")


def reply(platform, comment_id, message, token):
    target = quote(comment_id,safe="")
    edge = "replies" if platform == "instagram" else "comments"
    return remote_id(call("POST",f"{GRAPH}/{target}/{edge}",token=token,data={"message":message},actual_publish=True))

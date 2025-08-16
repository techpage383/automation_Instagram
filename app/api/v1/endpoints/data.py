"""
データ取得エンドポイント
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime, timezone, timedelta

from app.core.database import get_db
from app.models.user import User
from app.models.post import Post, PostInsight
from app.models.account import InstagramAccount
from app.core.auth import get_current_user

router = APIRouter()


class PostResponse(BaseModel):
    """投稿レスポンス"""
    id: int
    instagram_media_id: str
    instagram_permalink: Optional[str]
    media_type: str
    media_url: Optional[str]
    thumbnail_url: Optional[str]
    caption: Optional[str]
    timestamp: str
    like_count: int
    comments_count: int
    shares_count: int
    saves_count: int
    created_at: str
    
    class Config:
        from_attributes = True


class InsightResponse(BaseModel):
    """インサイトレスポンス"""
    id: int
    post_id: int
    insight_type: str
    value: float
    period: str
    collected_at: str
    
    class Config:
        from_attributes = True


class DataSummaryResponse(BaseModel):
    """データサマリーレスポンス"""
    total_posts: int
    total_insights: int
    total_likes: int
    total_comments: int
    total_shares: int
    total_saves: int
    average_engagement_rate: float


@router.get("/posts", response_model=List[PostResponse])
async def get_posts(
    account_id: Optional[int] = None,
    media_type: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """投稿データを取得"""
    query = db.query(Post).join(InstagramAccount).filter(
        InstagramAccount.user_id == current_user.id
    )
    
    if account_id:
        query = query.filter(Post.account_id == account_id)
    
    if media_type:
        query = query.filter(Post.media_type == media_type)
    
    posts = query.order_by(Post.timestamp.desc()).offset(offset).limit(limit).all()
    
    return posts


@router.get("/posts/{post_id}", response_model=PostResponse)
async def get_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """特定の投稿データを取得"""
    post = db.query(Post).join(InstagramAccount).filter(
        Post.id == post_id,
        InstagramAccount.user_id == current_user.id
    ).first()
    
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投稿が見つかりません"
        )
    
    return post


@router.get("/insights", response_model=List[InsightResponse])
async def get_insights(
    post_id: Optional[int] = None,
    account_id: Optional[int] = None,
    insight_type: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """インサイトデータを取得"""
    query = db.query(PostInsight).join(Post).join(InstagramAccount).filter(
        InstagramAccount.user_id == current_user.id
    )
    
    if post_id:
        query = query.filter(PostInsight.post_id == post_id)
    
    if account_id:
        query = query.filter(Post.account_id == account_id)
    
    if insight_type:
        query = query.filter(PostInsight.insight_type == insight_type)
    
    insights = query.order_by(PostInsight.collected_at.desc()).offset(offset).limit(limit).all()
    
    return insights


@router.get("/insights/{insight_id}", response_model=InsightResponse)
async def get_insight(
    insight_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """特定のインサイトデータを取得"""
    insight = db.query(PostInsight).join(Post).join(InstagramAccount).filter(
        PostInsight.id == insight_id,
        InstagramAccount.user_id == current_user.id
    ).first()
    
    if not insight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="インサイトが見つかりません"
        )
    
    return insight


@router.get("/summary", response_model=DataSummaryResponse)
async def get_data_summary(
    account_id: Optional[int] = None,
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """データサマリーを取得"""
    from datetime import datetime, timezone, timedelta
    
    # 期間を計算
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)
    
    # クエリを構築
    query = db.query(Post).join(InstagramAccount).filter(
        InstagramAccount.user_id == current_user.id,
        Post.timestamp >= start_date,
        Post.timestamp <= end_date
    )
    
    if account_id:
        query = query.filter(Post.account_id == account_id)
    
    posts = query.all()
    
    # 統計を計算
    total_posts = len(posts)
    total_likes = sum(post.like_count for post in posts)
    total_comments = sum(post.comments_count for post in posts)
    total_shares = sum(post.shares_count for post in posts)
    total_saves = sum(post.saves_count for post in posts)
    
    # エンゲージメント率を計算
    total_engagement = total_likes + total_comments + total_shares + total_saves
    total_followers = sum(post.account.followers_count for post in posts) if posts else 0
    average_engagement_rate = (total_engagement / (total_posts * total_followers) * 100) if total_posts > 0 and total_followers > 0 else 0
    
    # インサイト数
    insight_query = db.query(PostInsight).join(Post).join(InstagramAccount).filter(
        InstagramAccount.user_id == current_user.id,
        PostInsight.collected_at >= start_date,
        PostInsight.collected_at <= end_date
    )
    
    if account_id:
        insight_query = insight_query.filter(Post.account_id == account_id)
    
    total_insights = insight_query.count()
    
    return DataSummaryResponse(
        total_posts=total_posts,
        total_insights=total_insights,
        total_likes=total_likes,
        total_comments=total_comments,
        total_shares=total_shares,
        total_saves=total_saves,
        average_engagement_rate=round(average_engagement_rate, 2)
    )


@router.get("/analytics/engagement")
async def get_engagement_analytics(
    account_id: Optional[int] = None,
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """エンゲージメント分析データを取得"""
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import func
    
    # 期間を計算
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)
    
    # 日別エンゲージメントデータを取得
    query = db.query(
        func.date(Post.timestamp).label('date'),
        func.count(Post.id).label('posts_count'),
        func.sum(Post.like_count).label('total_likes'),
        func.sum(Post.comments_count).label('total_comments'),
        func.sum(Post.shares_count).label('total_shares'),
        func.sum(Post.saves_count).label('total_saves')
    ).join(InstagramAccount).filter(
        InstagramAccount.user_id == current_user.id,
        Post.timestamp >= start_date,
        Post.timestamp <= end_date
    )
    
    if account_id:
        query = query.filter(Post.account_id == account_id)
    
    results = query.group_by(func.date(Post.timestamp)).order_by(func.date(Post.timestamp)).all()
    
    analytics_data = []
    for result in results:
        total_engagement = result.total_likes + result.total_comments + result.total_shares + result.total_saves
        analytics_data.append({
            "date": result.date.isoformat(),
            "posts_count": result.posts_count,
            "total_likes": result.total_likes,
            "total_comments": result.total_comments,
            "total_shares": result.total_shares,
            "total_saves": result.total_saves,
            "total_engagement": total_engagement
        })
    
    return {
        "period": f"{days}日間",
        "data": analytics_data
    }


@router.get("/analytics/insights")
async def get_insights_analytics(
    account_id: Optional[int] = None,
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """インサイト分析データを取得"""
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import func
    
    # 期間を計算
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)
    
    # インサイトタイプ別の平均値を取得
    query = db.query(
        PostInsight.insight_type,
        func.avg(PostInsight.value).label('average_value'),
        func.count(PostInsight.id).label('count')
    ).join(Post).join(InstagramAccount).filter(
        InstagramAccount.user_id == current_user.id,
        PostInsight.collected_at >= start_date,
        PostInsight.collected_at <= end_date
    )
    
    if account_id:
        query = query.filter(Post.account_id == account_id)
    
    results = query.group_by(PostInsight.insight_type).all()
    
    insights_data = []
    for result in results:
        insights_data.append({
            "insight_type": result.insight_type,
            "average_value": round(float(result.average_value), 2),
            "count": result.count
        })
    
    return {
        "period": f"{days}日間",
        "data": insights_data
    }


@router.get("/export/csv")
async def export_data_csv(
    data_type: str = Query(..., regex="^(posts|insights|both)$"),
    account_id: Optional[int] = None,
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """データをCSV形式でエクスポート"""
    from datetime import datetime, timezone, timedelta
    import csv
    import io
    
    # 期間を計算
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    if data_type in ["posts", "both"]:
        # 投稿データをエクスポート
        query = db.query(Post).join(InstagramAccount).filter(
            InstagramAccount.user_id == current_user.id,
            Post.timestamp >= start_date,
            Post.timestamp <= end_date
        )
        
        if account_id:
            query = query.filter(Post.account_id == account_id)
        
        posts = query.all()
        
        # ヘッダーを書き込み
        writer.writerow([
            "投稿ID", "アカウント名", "メディアID", "メディアタイプ", "キャプション",
            "投稿日時", "いいね数", "コメント数", "シェア数", "保存数"
        ])
        
        # データを書き込み
        for post in posts:
            writer.writerow([
                post.id,
                post.account.instagram_username,
                post.instagram_media_id,
                post.media_type,
                post.caption or "",
                post.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                post.like_count,
                post.comments_count,
                post.shares_count,
                post.saves_count
            ])
    
    if data_type in ["insights", "both"]:
        # インサイトデータをエクスポート
        query = db.query(PostInsight).join(Post).join(InstagramAccount).filter(
            InstagramAccount.user_id == current_user.id,
            PostInsight.collected_at >= start_date,
            PostInsight.collected_at <= end_date
        )
        
        if account_id:
            query = query.filter(Post.account_id == account_id)
        
        insights = query.all()
        
        # ヘッダーを書き込み
        writer.writerow([
            "インサイトID", "投稿ID", "アカウント名", "インサイトタイプ",
            "値", "期間", "収集日時"
        ])
        
        # データを書き込み
        for insight in insights:
            writer.writerow([
                insight.id,
                insight.post_id,
                insight.post.account.instagram_username,
                insight.insight_type,
                insight.value,
                insight.period,
                insight.collected_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
    
    output.seek(0)
    csv_content = output.getvalue()
    
    return {
        "content": csv_content,
        "filename": f"instagram_data_{data_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    } 
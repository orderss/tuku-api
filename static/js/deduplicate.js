// 图片去重功能

// 文件级去重
async function deduplicateImages(method) {
    if (!confirm(`确定要执行${method === 'file' ? '文件级' : '内容级'}去重吗？\n\n此操作将删除重复/相似的图片，且不可恢复！`)) {
        return;
    }
    
    const btnHtml = event.target.innerHTML;
    event.target.disabled = true;
    event.target.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>处理中...';
    
    try {
        const response = await fetch('/api/images/deduplicate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                method: method
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            alert(`✅ ${data.message}\n\n总检查: ${data.total_checked} 张\n发现重复: ${data.duplicates_found} 张\n已删除: ${data.deleted_count} 张`);
            
            // 刷新图片墙
            if (typeof loadImages === 'function') {
                loadImages();
            } else {
                location.reload();
            }
        } else {
            alert('❌ 去重失败: ' + (data.error || '未知错误'));
        }
    } catch (error) {
        console.error('去重失败:', error);
        alert('❌ 去重失败: ' + error.message);
    } finally {
        event.target.disabled = false;
        event.target.innerHTML = btnHtml;
    }
}

// 显示内容级去重模态框
function showContentDeduplicateModal() {
    const threshold = prompt('请输入相似度阈值 (0-1)，数值越大要求越严格\n\n建议值:\n- 0.90: 非常相似\n- 0.95: 几乎一样 (推荐)\n- 0.98: 极其相似', '0.95');
    
    if (threshold === null) {
        return; // 用户取消
    }
    
    const thresholdNum = parseFloat(threshold);
    
    if (isNaN(thresholdNum) || thresholdNum < 0 || thresholdNum > 1) {
        alert('❌ 请输入0到1之间的数值');
        return;
    }
    
    if (!confirm(`确定要执行内容级去重吗？\n相似度阈值: ${(thresholdNum * 100).toFixed(0)}%\n\n此操作将删除相似的图片，且不可恢复！`)) {
        return;
    }
    
    const btnHtml = event.target.innerHTML;
    event.target.disabled = true;
    event.target.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>处理中...';
    
    fetch('/api/images/deduplicate', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            method: 'content',
            threshold: thresholdNum
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert(`✅ ${data.message}\n\n总检查: ${data.total_checked} 张\n检查对数: ${data.pairs_checked} 对\n发现相似: ${data.duplicates_found} 张\n已删除: ${data.deleted_count} 张\n相似度阈值: ${(data.threshold * 100).toFixed(0)}%`);
            
            // 刷新图片墙
            if (typeof loadImages === 'function') {
                loadImages();
            } else {
                location.reload();
            }
        } else {
            alert('❌ 去重失败: ' + (data.error || '未知错误'));
        }
    })
    .catch(error => {
        console.error('去重失败:', error);
        alert('❌ 去重失败: ' + error.message);
    })
    .finally(() => {
        event.target.disabled = false;
        event.target.innerHTML = btnHtml;
    });
}


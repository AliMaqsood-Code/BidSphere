from django.contrib import admin

from .models import Coupon, Promotion, PromotionRedemption

admin.site.register([Coupon, Promotion, PromotionRedemption])